import json
import os
import re
import tempfile
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from transcriber import Transcriber
from analyzer import AudioAnalyzer
from evaluator import Evaluator
from utils import convert_ogg_to_wav, cleanup_temp_files

# Replace with your bot token or set TELEGRAM_BOT_TOKEN environment variable
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "8740289322:AAHzO4Qar0l4wcKKv30iNECBfkTZS2ckPOc")

class SpeechBot:
    def __init__(self):
        self.transcriber = Transcriber()
        self.analyzer = AudioAnalyzer()
        self.evaluator = Evaluator()
        self.guide_path = "config/guide.txt"
        self.waiting_for_expected_transcript = False
        self.current_transcription = ""
        self.current_features = {}
        self.requires_transcript_match = False

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(
            "Welcome to the Speech Evaluation Bot By Sayed Farhan ! Send me a voice message to get evaluated."
        )

    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(
            "Send a voice message, and I'll transcribe it, analyze it, and evaluate it based on the rubric.\n"
            "You can also update the rubric with /setrubric or send a JSON object directly.\n"
            "Save a guide text with /setguide and view it with /guide."
        )

    async def set_guide(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        raw = update.message.text.partition(" ")[2].strip()
        if not raw:
            await update.message.reply_text(
                "Send the guide text after /setguide. Paste your full evaluation guide message."
            )
            return

        self.save_guide(raw)
        self.update_rubric_from_guide(raw)
        await update.message.reply_text(
            "Guide saved successfully and rubric updated. Use /guide to view the current evaluation instructions."
        )

    async def show_guide(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not os.path.exists(self.guide_path):
            await update.message.reply_text("No guide has been saved yet.")
            return

        with open(self.guide_path, 'r', encoding='utf-8') as f:
            guide_text = f.read().strip()

        await update.message.reply_text(f"Current guide:\n{guide_text}")

    def save_guide(self, guide_text: str):
        os.makedirs(os.path.dirname(self.guide_path), exist_ok=True)
        with open(self.guide_path, 'w', encoding='utf-8') as f:
            f.write(guide_text)

    def update_rubric_from_guide(self, guide_text: str):
        sections = self.parse_guide_sections(guide_text)
        defaults = [
            {
                "question": "Were any words slurred or mispronounced?",
                "choices": ["Most words", "Several words", "Maybe one", "Pronunciation seems fine", "Pronunciation is perfect"]
            },
            {
                "question": "How connected do they seem to be to the person they're speaking to? Would you consider the emotional tone of this voice to be:",
                "choices": ["Very Disconnected", "Disconnected", "Neutral / Not sure", "Connected", "Very Connected"]
            },
            {
                "question": "How would you rate the speakers delivery?",
                "choices": ["Very unnatural", "Unnatural", "Neutral / Not sure", "Natural", "Very natural"]
            },
            {
                "question": "How would you rate the audio quality of the sample? Excellent audio should be clear and free from audio glitches or audio distortions like fuzziness",
                "choices": ["Very poor", "Poor", "Ok", "Good", "Excellent"]
            },
            {
                "question": "Which of the following best matches your overall opinion of this sample:",
                "choices": ["Very negative", "Negative", "Neutral", "Positive", "Very Positive"]
            }
        ]

        if len(sections) < 5:
            # Fill with parsed sections + defaults
            filled_sections = sections + defaults[len(sections):]
            sections = filled_sections
        rubric = {}
        categories = ["appropriateness", "connection", "delivery", "audio_quality", "overall"]
        for i, cat in enumerate(categories):
            section = sections[i] if i < len(sections) else defaults[i]
            choices = section.get("choices") or defaults[i]["choices"]
            rubric[cat] = {
                "weight": 0.2,
                "question": section.get("question", defaults[i]["question"]),
                "metric": self.guess_metric_from_question(section.get("question", defaults[i]["question"])),
                "choices": choices
            }
        self.evaluator.save_rubric(rubric)
        # Check if any question requires transcript matching
        self.requires_transcript_match = any(
            "transcript" in question.lower() or "صحيح" in question.lower()
            for cat in rubric.values()
            for question in [cat.get("question", "")]
        )

    def parse_guide_sections(self, guide_text: str):
        lines = [line.strip() for line in guide_text.splitlines() if line.strip()]
        sections = []
        current = None

        for line in lines:
            if self.is_question_line(line):
                if current:
                    sections.append(current)
                current = {"question": self.clean_question_text(line), "choices": []}
            elif current:
                if self.is_choice_line(line):
                    current["choices"].append(self.clean_choice_text(line))
                else:
                    sections.append(current)
                    current = None

        if current:
            sections.append(current)

        return sections

    def is_question_line(self, text: str) -> bool:
        stripped = re.sub(r'^\d+[\.\)\-]*\s*', '', text)
        return (
            ('?' in text and len(stripped) > 10)
            or (text.endswith(':') and len(stripped) > 10)
        )

    def is_choice_line(self, text: str) -> bool:
        lowered = text.lower()
        prefixes = [
            'very ', 'several ', 'maybe ', 'most ', 'pronunciation', 'natural', 'unnatural',
            'good', 'poor', 'ok', 'excellent', 'positive', 'negative', 'neutral', 'connected',
            'disconnected', 'yes', 'no', 'likely', 'unlikely'
        ]
        if len(text) < 60 and not text.endswith('.'):
            return True
        return any(lowered.startswith(prefix) for prefix in prefixes)

    def clean_question_text(self, text: str) -> str:
        text = re.sub(r'^\d+[\.\)\-]*\s*', '', text)
        return text.strip()

    def clean_choice_text(self, text: str) -> str:
        choice = re.sub(r'^[\-\*\u2022\d\.\)\-]*\s*', '', text)
        return choice.strip()

    def guess_metric_from_question(self, question: str) -> str:
        lower = question.lower()
        if 'audio' in lower or 'quality' in lower or 'glitch' in lower or 'distortion' in lower:
            return 'clarity'
        return 'transcription'

    def build_thresholds(self, choices):
        if not choices:
            return []
        total = len(choices)
        step = 10.0 / total
        thresholds = []
        for i, label in enumerate(choices):
            minimum = i * step
            maximum = 10.0 if i == total - 1 else (i + 1) * step
            thresholds.append({
                'min': minimum,
                'max': maximum,
                'label': label,
                'score': float(i + 1)
            })
        return thresholds

    async def set_rubric(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        raw = update.message.text
        if raw.startswith("/setrubric"):
            raw = raw[len("/setrubric"):].strip()

        if not raw:
            await update.message.reply_text(
                "Send the rubric JSON after /setrubric, or send the JSON object directly as a message."
            )
            return

        try:
            rubric = json.loads(raw)
            self.evaluator.save_rubric(rubric)
            # Update flag
            self.requires_transcript_match = any(
                "transcript" in cat.get("question", "").lower() or "صحيح" in cat.get("question", "").lower()
                for cat in rubric.values()
            )
            await update.message.reply_text(
                "Rubric updated successfully. Send a voice message now to evaluate with the new guide."
            )
        except json.JSONDecodeError:
            # If not JSON, try to save as guide and update rubric from it
            try:
                self.save_guide(raw)
                self.update_rubric_from_guide(raw)
                await update.message.reply_text(
                    "Guide saved and rubric updated from text. Use /rubric to check."
                )
            except Exception as e:
                await update.message.reply_text(f"Invalid input: {str(e)}")
        except ValueError as e:
            await update.message.reply_text(f"Rubric error: {str(e)}")

    async def show_rubric(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        current = json.dumps(self.evaluator.rubric, indent=2, ensure_ascii=False)
        await update.message.reply_document(
            document=current.encode('utf-8'),
            filename='rubric.json',
            caption='Current rubric'
        )

    async def handle_text(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        text = update.message.text.strip()

        if self.waiting_for_expected_transcript:
            expected_transcript = text
            transcription = self.current_transcription
            features = self.current_features

            # Compare transcripts
            is_correct = transcription.strip().lower() == expected_transcript.strip().lower()
            match_label = "Yes, it matches perfectly" if is_correct else "No, there are differences"

            # Evaluate with the match answer
            score, breakdown, answers = self.evaluator.evaluate(transcription, features)
            # Override the transcript match question if exists
            for cat, ans in answers.items():
                if "transcript" in ans['question'].lower() or "صحيح" in ans['question'].lower():
                    ans['label'] = match_label
                    ans['note'] = f"Expected: {expected_transcript}\nActual: {transcription}"

            comment = self.evaluator.build_comment(answers)

            # Format response
            response = "🎧 Audio Evaluation\n\n"
            response += f"Transcript:\n{transcription}\n\n"
            for index, item in enumerate(answers.values(), start=1):
                response += f"{index}️⃣ {item['question']}\n\n"
                response += f"👉 {item['label']}\n"
                if item.get('note'):
                    response += f"({item['note']})\n"
                response += "\n"
            response += "✍️ Comment:\n\n"
            response += comment

            await update.message.reply_text(response)

            # Reset
            self.waiting_for_expected_transcript = False
            self.current_transcription = ""
            self.current_features = {}
            return

        if text.startswith("{") and text.endswith("}"):
            try:
                rubric = json.loads(text)
                self.evaluator.save_rubric(rubric)
                # Update flag
                self.requires_transcript_match = any(
                    "transcript" in cat.get("question", "").lower() or "صحيح" in cat.get("question", "").lower()
                    for cat in rubric.values()
                )
                await update.message.reply_text(
                    "Rubric updated successfully. Send a voice message now to evaluate with the new guide."
                )
                return
            except json.JSONDecodeError as e:
                await update.message.reply_text(f"Invalid JSON: {str(e)}")
                return
            except ValueError as e:
                await update.message.reply_text(f"Rubric error: {str(e)}")
                return

        if len(text.splitlines()) >= 5:
            self.save_guide(text)
            self.update_rubric_from_guide(text)
            await update.message.reply_text(
                "Evaluation guide saved successfully and rubric updated. You can use /guide to view it anytime."
            )
            return

        await update.message.reply_text(
            "Send a voice message to evaluate, or update the rubric using /setrubric with JSON.\n"
            "You can also send a multi-line guide text to save it for reference."
        )

    async def handle_voice(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        voice = update.message.voice
        if not voice:
            return

        # Send processing message
        processing_msg = await update.message.reply_text("Processing your voice message...")

        # Download voice file
        file = await context.bot.get_file(voice.file_id)
        ogg_path = tempfile.mktemp(suffix=".ogg")
        wav_path = tempfile.mktemp(suffix=".wav")

        try:
            await file.download_to_drive(ogg_path)

            # Convert to WAV
            convert_ogg_to_wav(ogg_path, wav_path)

            # Transcribe
            transcription = self.transcriber.transcribe(wav_path)

            # Analyze
            features = self.analyzer.analyze(wav_path)

            if self.requires_transcript_match:
                self.current_transcription = transcription
                self.current_features = features
                self.waiting_for_expected_transcript = True
                await processing_msg.edit_text(
                    "🎧 Audio processed. Now, please send the expected transcript from the task to compare and answer the question."
                )
                return

            # Evaluate
            score, breakdown, answers = self.evaluator.evaluate(transcription, features)
            comment = self.evaluator.build_comment(answers)

            # Format response
            response = "🎧 Audio Evaluation\n\n"
            response += f"Transcript:\n{transcription}\n\n"
            for index, item in enumerate(answers.values(), start=1):
                response += f"{index}️⃣ {item['question']}\n\n"
                response += f"👉 {item['label']}\n"
                if item.get('note'):
                    response += f"({item['note']})\n"
                response += "\n"
            response += "✍️ Comment:\n\n"
            response += comment

            await processing_msg.edit_text(response)

        except Exception as e:
            await processing_msg.edit_text(f"An error occurred: {str(e)}")
        finally:
            cleanup_temp_files(ogg_path, wav_path)

def main():
    bot = SpeechBot()
    application = Application.builder().token(TOKEN).request_kwargs({'read_timeout': 60, 'connect_timeout': 20}).build()

    application.add_handler(CommandHandler("start", bot.start))
    application.add_handler(CommandHandler("help", bot.help_command))
    application.add_handler(CommandHandler("setguide", bot.set_guide))
    application.add_handler(CommandHandler("guide", bot.show_guide))
    application.add_handler(CommandHandler("setrubric", bot.set_rubric))
    application.add_handler(CommandHandler("rubric", bot.show_rubric))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, bot.handle_text))
    application.add_handler(MessageHandler(filters.VOICE, bot.handle_voice))

    print("Bot is starting... waiting for Telegram updates.")
    print("Send /start to the bot on Telegram to verify it is working.")
    application.run_polling()

if __name__ == "__main__":
    main()