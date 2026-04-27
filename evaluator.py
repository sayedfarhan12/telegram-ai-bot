import json
import os

class Evaluator:
    DEFAULT_METRICS = {
        "fluency": "speed",
        "clarity": "clarity",
        "pronunciation": "volume",
        "appropriateness": "transcription",
        "connection": "transcription",
        "delivery": "transcription",
        "audio_quality": "clarity",
        "overall": "transcription"
    }

    NOTE_TEMPLATES = {
        "appropriateness": {
            "Most words": "معظم الكلمات مشوشة أو خاطئة النطق.",
            "Several words": "عدة كلمات مشوشة أو خاطئة النطق.",
            "Maybe one": "ربما كلمة واحدة مشوشة.",
            "Pronunciation seems fine": "النطق يبدو جيدًا.",
            "Pronunciation is perfect": "النطق مثالي."
        },
        "connection": {
            "Very Disconnected": "الكلام يبدو بعيدًا بدون مخاطبة مباشرة.",
            "Disconnected": "الإحساس بالتواصل ضعيف إلى حد ما.",
            "Neutral / Not sure": "التواصل محايد وغير واضح.",
            "Connected": "يبدو الحديث موجهًا ولديه إحساس بالتفاعل.",
            "Very Connected": "يشعر المتلقي بأنه داخل الحوار ومتفاعل معه."
        },
        "delivery": {
            "Very unnatural": "الإلقاء متقطع وغير سلس.",
            "Unnatural": "الإلقاء يحتاج مزيدًا من الطراوة والطبيعية.",
            "Neutral / Not sure": "الإلقاء مقبول لكنه لا يزال غير مميز.",
            "Natural": "الإلقاء يبدو طبيعيًا وسلسًا.",
            "Very natural": "الإلقاء مريح وسلس للغاية."
        },
        "audio_quality": {
            "Very poor": "الصوت مشوش جدًا وغير واضح.",
            "Poor": "جودة الصوت ضعيفة وتحتاج تحسين.",
            "Ok": "جودة الصوت مقبولة ولكن ليست ممتازة.",
            "Good": "الصوت واضح وجودته جيدة.",
            "Excellent": "الصوت واضح ونظيف جدًا."
        },
        "overall": {
            "Very negative": "التقييم العام سلبي جدًا.",
            "Negative": "التقييم العام سلبي.",
            "Neutral": "التقييم العام محايد.",
            "Positive": "التقييم العام إيجابي.",
            "Very Positive": "التقييم العام إيجابي جدًا ومريح."
        }
    }

    def __init__(self, rubric_path="config/rubric.json"):
        self.rubric_path = rubric_path
        self.rubric = self.load_rubric()

    def load_rubric(self):
        """
        Load the rubric from JSON file.
        """
        with open(self.rubric_path, 'r', encoding='utf-8') as f:
            rubric = json.load(f)
        self.validate_rubric(rubric)
        return rubric

    def validate_rubric(self, rubric):
        if not isinstance(rubric, dict):
            raise ValueError("Rubric must be a JSON object with category keys.")

        for category, config in rubric.items():
            if not isinstance(config, dict):
                raise ValueError(f"Rubric category '{category}' must be an object.")
            if "weight" not in config:
                raise ValueError(f"Rubric category '{category}' must include a weight.")
            weight = config.get("weight")
            if not isinstance(weight, (int, float)):
                raise ValueError(f"Rubric category '{category}' weight must be numeric.")

        return True

    def save_rubric(self, rubric):
        self.validate_rubric(rubric)
        with open(self.rubric_path, 'w', encoding='utf-8') as f:
            json.dump(rubric, f, indent=2, ensure_ascii=False)
        self.rubric = rubric
        return rubric

    def reload_rubric(self):
        self.rubric = self.load_rubric()

    def evaluate(self, transcription, features):
        scores = {}
        answers = {}
        total_weight = 0
        weighted_sum = 0

        for category, config in self.rubric.items():
            weight = config.get("weight", 0)
            raw_score = self.compute_category_score(category, config, transcription, features)
            question = config.get("question", category.replace("_", " ").capitalize())
            label = self.get_answer_label(raw_score, config)
            answer_score = self.score_from_label(label, config)
            answers[category] = {
                "question": question,
                "label": label,
                "note": self.get_answer_note(category, label)
            }
            scores[category] = answer_score
            max_score = self.get_max_score(config)
            if max_score > 0:
                normalized = answer_score / max_score
            else:
                normalized = 0
            weighted_sum += normalized * weight
            total_weight += weight

        final_score = 0 if total_weight == 0 else weighted_sum / total_weight * 10
        final_score = min(10, max(0, final_score))

        return final_score, scores, answers

    def compute_category_score(self, category, config, transcription, features):
        metric_name = config.get("metric", self.DEFAULT_METRICS.get(category))
        if metric_name == "transcription":
            return self.compute_transcription_score(category, transcription, features)

        if metric_name is None:
            return 0.0

        if "thresholds" in config:
            return self.apply_thresholds(features.get(metric_name, 0), config["thresholds"])

        if metric_name in features:
            return self.default_score(metric_name, features[metric_name], category)

        return 0.0

    def compute_transcription_score(self, category, transcription, features):
        text_features = self.analyze_transcription(transcription)

        if category == "appropriateness":
            return self.score_appropriateness(text_features, features)
        if category == "connection":
            return self.score_connection(text_features)
        if category == "delivery":
            return self.score_delivery(text_features, features)
        if category == "overall":
            return self.score_overall(text_features, features)

        return 0.0

    def analyze_transcription(self, transcription):
        text = (transcription or "").strip()
        lower = text.lower()
        return {
            "direct_address": bool(
                " you " in lower or lower.startswith("you") or "your " in lower or "u " in lower
            ),
            "question": bool("?" in lower or any(phrase in lower for phrase in ["would you", "could you", "can you", "will you", "do you"])),
            "polite": bool(
                any(phrase in lower for phrase in ["please", "thank you", "would you like", "could you", "let me know", "remind you", "if you're free", "when you're free", "to be fair"])
            ),
            "assistant_style": bool(
                any(phrase in lower for phrase in ["would you like", "remind you", "check back", "note it down", "let me know", "i can", "i'll", "i will"])
            ),
            "urgent_tone": bool(
                any(word in lower for word in ["urgent", "important", "must", "needs", "need", "right away", "as soon as possible"])
            ),
            "negative_label": bool(
                any(word in lower for word in ["spam", "scam", "caller", "persistent spam"])
            ),
            "length": len(text.split())
        }

    def score_appropriateness(self, text_features, features):
        score = 2.0  # خفض أكثر ليطابق "Maybe one"
        clarity = features.get("clarity", 0)
        speed = features.get("speed", 0)

        if clarity >= 0.035:
            score += 1.0  # تحسين
        elif clarity >= 0.028:
            score += 0.5
        elif clarity < 0.02:
            score -= 0.5  # تدهور

        if 90 <= speed <= 180:
            score += 0.5
        elif speed < 70 or speed > 220:
            score -= 0.5

        if text_features["assistant_style"]:
            score += 0.5
        if text_features["negative_label"] and not text_features["polite"]:
            score -= 0.5

        return min(5.0, max(1.0, score))  # من 1 إلى 5

    def score_connection(self, text_features):
        score = 3.0
        if text_features["direct_address"]:
            score += 1.0
        if text_features["question"]:
            score += 1.0
        if text_features["assistant_style"] or text_features["polite"]:
            score += 1.0
        if text_features["negative_label"]:
            score += 0.5
        return min(5.0, max(1.0, score))

    def score_delivery(self, text_features, features):
        score = 3.0
        speed = features.get("speed", 0)
        if 85 <= speed <= 200:
            score += 1.0
        elif speed < 70 or speed > 220:
            score -= 0.5
        if text_features["question"] or text_features["assistant_style"]:
            score += 0.5
        if text_features["length"] > 8:
            score += 0.5
        return min(5.0, max(1.0, score))

    def score_overall(self, text_features, features):
        base = (self.score_appropriateness(text_features, features) + self.score_connection(text_features) + self.score_delivery(text_features, features)) / 3.0
        if text_features["assistant_style"]:
            base += 0.5
        clarity = features.get("clarity", 0)
        if clarity >= 0.03:
            base += 0.5
        return min(5.0, max(1.0, base))

    def apply_thresholds(self, value, thresholds):
        for threshold in thresholds:
            minimum = threshold.get("min", float("-inf"))
            maximum = threshold.get("max", float("inf"))
            if minimum <= value <= maximum:
                return float(threshold.get("score", 0))
        return float(thresholds[-1].get("score", 0)) if thresholds else 0.0

    def default_score(self, metric, value, category):
        if metric == "speed":
            if value < 100:
                return min(5, max(1, round(value / 100 * 2.5) + 1))
            if value > 200:
                return min(5, max(1, 5 - round((value - 200) / 50 * 1.25)))
            return 3

        if metric == "clarity":
            return min(5, max(1, 1 + round(value * 4)))

        if metric == "volume":
            return min(5, max(1, 1 + round(value * 4)))

        return min(5, max(1, round(float(value) / 2) + 1))

    def get_answer_label(self, score, config):
        choices = config.get("choices") or []
        if choices:
            index = min(len(choices) - 1, int(score) - 1)  # score من 1 إلى len(choices)
            return choices[index]

        return f"{score:.1f}/10"

    def score_from_label(self, label, config):
        choices = config.get("choices") or [t.get("label") for t in config.get("thresholds", []) if t.get("label")]
        if label in choices:
            return float(choices.index(label) + 1)
        for index, threshold in enumerate(config.get("thresholds", [])):
            if threshold.get("label") == label:
                return float(index + 1)
        return 0.0

    def get_max_score(self, config):
        choices = config.get("choices")
        if isinstance(choices, list) and len(choices) > 0:
            return float(len(choices))
        thresholds = config.get("thresholds") or []
        if isinstance(thresholds, list) and len(thresholds) > 0:
            return float(len(thresholds))
        return 10.0

    def get_answer_note(self, category, label):
        return self.NOTE_TEMPLATES.get(category, {}).get(label, "")

    def build_comment(self, answers):
        points = []
        appropriateness = answers.get("appropriateness")
        delivery = answers.get("delivery")
        connection = answers.get("connection")
        audio_quality = answers.get("audio_quality")
        overall = answers.get("overall")

        if appropriateness:
            points.append(
                f"The style feels {appropriateness['label'].lower()} for the message."
            )
        if delivery:
            points.append(
                f"Delivery sounds {delivery['label'].lower()} and easy to follow."
            )
        if connection:
            points.append(
                f"The voice appears {connection['label'].lower()}, with a clear sense of engagement."
            )
        if audio_quality:
            points.append(
                f"Audio quality is {audio_quality['label'].lower()}, so the message is easy to hear."
            )
        if overall:
            points.append(
                f"Overall impression is {overall['label'].lower()} for this recording."
            )

        if not points:
            return "This sample gives a generally clear and balanced impression."

        return " ".join(points[:3])