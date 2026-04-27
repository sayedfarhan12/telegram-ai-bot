# Telegram Speech Evaluation Bot

A Telegram bot that evaluates speech from voice messages using Whisper transcription and audio analysis.

## Features

- Receives voice messages from Telegram
- Transcribes speech using OpenAI Whisper
- Analyzes audio features (volume, speed, clarity)
- Evaluates speech based on a configurable rubric
- Returns structured feedback and score

## Setup

1. Create a Telegram bot:
   - Message @BotFather on Telegram
   - Use `/newbot` to create a new bot
   - Get the API token

2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

3. Set your bot token in `bot.py`:
   ```python
   TOKEN = "YOUR_BOT_TOKEN_HERE"
   ```

4. Configure the evaluation rubric in `config/rubric.json`:
   - Edit weights for each category
   - Currently supports fluency, clarity, pronunciation

5. Run the bot:
   ```
   python bot.py
   ```

## Usage

- Send `/start` to get welcome message
- Send `/help` for instructions
- Send a voice message to get evaluation
- Use `/setrubric` followed by JSON to update rubric rules
- Use `/rubric` to view the current rubric
- Use `/setguide` to save a text guide for reference
- Use `/guide` to view the saved guide
- Use `/help` to see command instructions


## Rubric Configuration

The `config/rubric.json` file defines the evaluation categories, weights, questions, and answer choices. Example:

```json
{
  "appropriateness": {
    "weight": 0.2,
    "question": "How appropriate is the speaking style?",
    "metric": "speed",
    "choices": [
      "Very inappropriate",
      "Inappropriate",
      "Neutral / Not Sure",
      "Appropriate",
      "Very appropriate"
    ]
  }
}
```

- `question` defines the output label for the category
- `metric` maps the category to an audio feature
- `choices` determine the answer labels returned by the bot
- `thresholds` can define score ranges for each choice

Scores are calculated automatically and weighted to produce a final score out of 10.

## Project Structure

- `bot.py`: Main Telegram bot logic
- `transcriber.py`: Speech-to-text using Whisper
- `analyzer.py`: Audio feature extraction with Librosa
- `evaluator.py`: Rubric-based scoring
- `utils.py`: Audio conversion utilities
- `config/rubric.json`: User-defined evaluation rubric
- `requirements.txt`: Python dependencies