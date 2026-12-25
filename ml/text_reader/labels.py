"""What the text reader labels (SRS §10.0): one value per yes/no question of the question bank.

The list is the YES_NO_UNSURE questions of the demo_v1 bank, in bank order. It is written out here so the
Colab notebook runs without the backend; a test checks that it still matches the bank.
"""

QUESTIONS = (
    "Q_FEVER",
    "Q_RUNNY_NOSE",
    "Q_SNEEZING",
    "Q_SORE_THROAT",
    "Q_PAIN_SWALLOWING",
    "Q_COUGH",
    "Q_HEADACHE",
    "Q_HEAD_BAND",
    "Q_LOOSE_STOOLS",
    "Q_STOMACH_CRAMPS",
    "Q_BURNING_AFTER_MEALS",
    "Q_SOUR_TASTE",
    "Q_BREATHING_DIFFICULTY",
    "Q_HIGH_FEVER",
    "Q_STIFF_NECK",
    "Q_SUDDEN_SEVERE_HEADACHE",
    "Q_BLOOD_IN_STOOL",
    "Q_DEHYDRATION",
    "Q_CHEST_PAIN_EFFORT",
)

YES = "YES"
NO = "NO"
NOT_MENTIONED = "NOT_MENTIONED"
VALUES = (NOT_MENTIONED, YES, NO)  # class index 0, 1, 2 of each question in the model's output
LANGUAGES = ("fr", "ar")
