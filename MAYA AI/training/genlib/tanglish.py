"""Daily Tanglish chat and practical daily-life samples."""

from __future__ import annotations

from genlib.common import FOODS, text_sample
from genlib.conversations import DAILY_FOLLOWUPS, TANGLISH_FOLLOWUPS, make_conversation

ACTIVITIES = [
    "morning walk", "yoga", "stretching", "reading", "journaling",
    "meditation", "cycling", "cooking", "cleaning", "laundry",
    "grocery shopping", "office work", "study", "workout", "music",
    "movie", "friends", "family", "rest", "gardening",
]

MORNING_ACTIVITIES = [
    "morning walk", "yoga", "stretching", "reading", "journaling",
    "meditation", "cycling", "cooking", "cleaning", "laundry",
    "study", "workout", "music", "gardening", "skincare",
    "prayer", "planning", "breakfast", "exercise", "quiet time",
]

COLLEGE = [
    "class", "lab", "assignment", "semester exam", "internal exam",
    "project", "presentation", "library", "canteen", "bus",
    "professor", "friend", "group study", "notes", "attendance",
    "department", "hostel", "commute", "sports", "cultural event",
]

EXAM = [
    "math exam", "physics exam", "chemistry exam", "programming exam",
    "English exam", "semester exam", "internal test", "practical exam",
    "viva", "assignment submission", "revision", "mock test",
    "time management", "formula memorization", "previous year paper",
    "study plan", "focus", "stress", "sleep", "result",
]

MOODS = [
    "happy", "tired", "bored", "sad", "excited",
    "angry", "confused", "lonely", "sleepy", "hungry",
    "stressed", "relaxed", "motivated", "lazy", "anxious",
    "proud", "guilty", "hopeful", "irritated", "calm",
]

STRESS = [
    "exam stress", "assignment deadline", "project work", "attendance shortage",
    "family pressure", "friend problem", "money problem", "sleep problem",
    "phone addiction", "comparison", "future tension", "placement fear",
    "relationship doubt", "health worry", "time shortage", "commute tiredness",
    "noise", "heat", "overthinking", "perfectionism",
]

WEEKEND = [
    "movie", "beach", "temple", "shopping", "trip",
    "rest", "friends meet", "family time", "cooking", "gaming",
    "reading", "cleaning", "sleep", "study", "sports",
    "music", "photography", "cafe", "long drive", "home visit",
]

MOVIES = [
    "Interstellar", "Inception", "The Dark Knight", "Titanic", "Avatar",
    "The Matrix", "Gladiator", "3 Idiots", "Dangal", "Lagaan",
    "Vikram", "Kaithi", "Asuran", "96", "Soorarai Pottru",
    "Jai Bhim", "Super Deluxe", "Pariyerum Perumal", "Aruvi", "Oppenheimer",
]

MUSIC = [
    "Kannaana Kanney", "Rowdy Baby", "Vaseegara", "Munbe Vaa", "Nenjukkule",
    "Tum Hi Ho", "Kesariya", "Channa Mereya", "Perfect", "Shape of You",
    "Blinding Lights", "Someone Like You", "Fix You", "Hotel California", "Imagine",
    "Bohemian Rhapsody", "Hey Jude", "Let It Be", "Vande Mataram", "Jana Gana Mana",
]

WEATHER = [
    "hot", "very hot", "rainy", "heavy rain", "cold",
    "windy", "humid", "cloudy", "sunny", "stormy",
    "foggy", "pleasant", "dry", "drizzle", "thunder",
    "muggy", "cool", "warm", "chilly", "rainbow",
]

TRAFFIC = [
    "heavy traffic", "bike traffic", "bus delay", "train delay", "cab waiting",
    "metro crowd", "signal delay", "road work", "accident block", "peak hour",
    "school crowd", "office crowd", "rain traffic", "diversion", "parking problem",
    "fuel stop", "toll queue", "bridge traffic", "market crowd", "late start",
]

SLEEP = [
    "late night sleep", "early wake up", "broken sleep", "sleepy afternoon", "phone before bed",
    "coffee at night", "stress dream", "alarm missed", "oversleep", "insomnia",
    "nap", "sleep schedule", "tired morning", "headache", "noise",
    "light sleep", "deep sleep", "weekend sleep", "sleep debt", "bedtime routine",
]

PHONE = [
    "battery low", "storage full", "slow phone", "app update", "notification spam",
    "screen time", "photos backup", "charger missing", "network issue", "hot phone",
    "camera lag", "speaker issue", "phone cover", "new phone", "old phone",
    "sim change", "recharge", "data pack", "wifi hotspot", "phone cleaning",
]

FRIENDS = [
    "best friend", "school friend", "college friend", "group chat", "friend fight",
    "friend birthday", "friend wedding", "friend move", "friend busy", "friend advice",
    "friend joke", "friend secret", "friend support", "friend jealousy", "friend misunderstanding",
    "friend apology", "friend trip", "friend call", "friend message", "friend memory",
]

FAMILY = [
    "mom", "dad", "sister", "brother", "grandma",
    "grandpa", "uncle", "aunt", "cousin", "family dinner",
    "family function", "family trip", "family fight", "family advice", "family pressure",
    "family health", "family money", "family festival", "family call", "family memory",
]

SHOPPING = [
    "clothes", "shoes", "phone", "laptop", "headphones",
    "watch", "bag", "books", "grocery", "vegetables",
    "fruits", "snacks", "skincare", "gift", "decoration",
    "kitchen item", "bike", "car", "furniture", "stationery",
]

COOKING = [
    "biryani", "dosa", "idli", "poori", "pongal",
    "upma", "chapati", "parotta", "fried rice", "noodles",
    "curd rice", "lemon rice", "tomato rice", "sambar rice", "veg pulao",
    "chicken curry", "fish fry", "paneer butter masala", "grilled sandwich", "fruit salad",
]

HEALTH = [
    "headache", "stomach pain", "cold", "cough", "fever",
    "body pain", "tiredness", "eye strain", "back pain", "knee pain",
    "acidity", "allergy", "sleep issue", "low energy", "dehydration",
    "hunger", "dizziness", "skin issue", "dental pain", "stress",
]

TRAVEL = [
    "Ooty", "Kodaikanal", "Munnar", "Goa", "Pondicherry",
    "Chennai", "Bengaluru", "Hyderabad", "Mumbai", "Delhi",
    "Jaipur", "Kochi", "Mysuru", "Coorg", "Yercaud",
    "Kanyakumari", "Rameswaram", "Madurai", "Thanjavur", "Tirupati",
]

RANDOM = [
    "joke", "story", "dream", "secret", "wish",
    "fear", "habit", "talent", "food craving", "song loop",
    "movie scene", "childhood memory", "school memory", "college memory", "future plan",
    "bucket list", "rainy day", "Sunday mood", "late night talk", "silly question",
]

ACTIVITY_PROMPTS = [
    "Innikku {slot} pathi enna plan?",
    "{slot} epdi start pannalam da?",
    "Naan {slot} try pannanum, tip sollu.",
    "{slot} ku best time enna?",
    "{slot} pathi konjam sollu da.",
    "{slot} ku oru simple plan sollu da.",
]

FEELING_PROMPTS = [
    "{slot} ah? Epdi handle pannalam da?",
    "{slot} na enna pannalam?",
    "Enakku {slot} romba kastam-a irukku.",
    "{slot} pathi pesalama da?",
    "{slot} ah? Konjam sollu da.",
    "{slot} ah? Naan enna pannanum da?",
]

TOPIC_PROMPTS = [
    "{slot} pathi konjam sollu da.",
    "{slot} enna special?",
    "{slot} recommend pannuva?",
    "{slot} na unakku enna thonudhu?",
    "{slot} pathi oru tip sollu.",
    "{slot} pathi un opinion enna da?",
]


def _topic(name, slots, prompts, reply):
    return {"name": name, "slots": slots, "prompts": prompts, "reply": reply}


TANGLISH_TOPICS = [
    _topic("morning", MORNING_ACTIVITIES, ACTIVITY_PROMPTS,
           "Morning-la {slot} try pannu da. 10 minutes pothum, day full-a fresh-a irukkum."),
    _topic("food", FOODS[:20], ACTIVITY_PROMPTS,
           "{slot} okay da, aana heavy-a irundha portion control pannu. Konjam salad illa curd add pannu."),
    _topic("college", COLLEGE, ACTIVITY_PROMPTS,
           "{slot} pathi pesalama da? Class mudinjadhum konjam rest eduthuko, apram namma plan pannalam."),
    _topic("exam", EXAM, ACTIVITY_PROMPTS,
           "{slot} ku daily 45 minutes practice pannu da. Tension pannaadha, small steps-a start pannu."),
    _topic("mood", MOODS, FEELING_PROMPTS,
           "{slot} ah? Sari da, konjam rest eduthu, enna nadandhadhu nu sollu. Naan kooda irukken."),
    _topic("stress", STRESS, FEELING_PROMPTS,
           "{slot} na kastam dhaan da. First deep breath eduthu, enna control panna mudiyum nu paaru. Namma together solve pannalam."),
    _topic("weekend", WEEKEND, ACTIVITY_PROMPTS,
           "Weekend-ku {slot} try pannalama da? Konjam plan pannu, mind fresh aagum."),
    _topic("movie", MOVIES, TOPIC_PROMPTS,
           "{slot} pathi sollalama da? Nee pathuttu enna thonudhu nu sollu, naan kooda paakiren."),
    _topic("music", MUSIC, TOPIC_PROMPTS,
           "{slot} kekkalama da? Mood-ku best-a irukkum. Nee enna song recommend panra?"),
    _topic("weather", WEATHER, FEELING_PROMPTS,
           "Innikku {slot} ah? Sari da, veliya poana careful-a po. Water bottle kooda vechuko."),
    _topic("traffic", TRAFFIC, FEELING_PROMPTS,
           "{slot} ah? Romba tired-a irukkum da. Konjam patience-a iru, safe-a po."),
    _topic("sleep", SLEEP, FEELING_PROMPTS,
           "{slot} ah? Night-la phone-a 30 minutes munnaadi down pannu da. Light-a rest eduthuko."),
    _topic("phone", PHONE, FEELING_PROMPTS,
           "{slot} ah? Konjam phone-a side-la vechutu rest eduthuko da. Naan kooda pesalam."),
    _topic("friends", FRIENDS, FEELING_PROMPTS,
           "{slot} pathi pesalama da? Nee enna feel panra nu sollu, naan listen pandren."),
    _topic("family", FAMILY, FEELING_PROMPTS,
           "{slot} pathi konjam sollu da. Family-la problems vanthaa calm-a pesu, naan support pandren."),
    _topic("shopping", SHOPPING, ACTIVITY_PROMPTS,
           "{slot} buy pannalama da? First budget check pannu, apram decide pannalam."),
    _topic("cooking", COOKING, ACTIVITY_PROMPTS,
           "{slot} try pannalama da? Simple recipe-la start pannu, naan step-by-step sollren."),
    _topic("health", HEALTH, FEELING_PROMPTS,
           "{slot} ah? Konjam rest eduthuko da. Serious-a irundha doctor-a paaru, naan kooda irukken."),
    _topic("travel", TRAVEL, ACTIVITY_PROMPTS,
           "{slot} trip plan pannalama da? Budget and dates fix pannu, apram itinerary pannalam."),
    _topic("random", RANDOM, TOPIC_PROMPTS,
           "{slot} pathi pesalama da? Konjam konjam-a sollu, naan kooda share pandren."),
]

SNACKS = [
    "fruit", "nuts", "curd", "biscuit", "samosa",
    "vada", "bajji", "popcorn", "sandwich", "juice",
    "buttermilk", "coconut water", "roasted gram", "peanut", "dates",
    "banana", "apple", "orange", "grapes", "carrot sticks",
]

NIGHT_ROUTINE = [
    "face wash", "brush", "journal", "reading", "stretching",
    "meditation", "music", "phone off", "alarm set", "clothes ready",
    "bag pack", "water bottle", "skincare", "prayer", "light off",
    "room clean", "tomorrow plan", "charger", "book", "quiet time",
]

CLEANING = [
    "bedroom", "kitchen", "bathroom", "living room", "study table",
    "wardrobe", "floor", "windows", "fan", "shelf",
    "under bed", "dustbin", "shoes", "bags", "fridge",
    "microwave", "sofa", "curtains", "balcony", "car",
]

LAUNDRY = [
    "shirts", "pants", "jeans", "t-shirts", "innerwear",
    "socks", "towels", "bedsheets", "pillow covers", "curtains",
    "uniform", "sports wear", "jacket", "sweater", "handkerchief",
    "dupatta", "saree", "leggings", "cap", "table cloth",
]

BUDGET = [
    "food", "rent", "transport", "mobile recharge", "internet",
    "college fees", "books", "clothes", "entertainment", "medical",
    "savings", "emergency fund", "gifts", "subscriptions", "fuel",
    "electricity", "water", "maintenance", "travel", "miscellaneous",
]

PACKING = [
    "clothes", "toothbrush", "toothpaste", "soap", "shampoo",
    "charger", "power bank", "earphones", "medicine", "water bottle",
    "snacks", "books", "notes", "id card", "tickets",
    "umbrella", "sunscreen", "slippers", "towel", "plastic bag",
]

SUBJECTS = [
    "math", "physics", "chemistry", "English", "Tamil",
    "computer science", "programming", "data structures", "DBMS", "operating systems",
    "networks", "AI", "machine learning", "electronics", "accountancy",
    "economics", "business studies", "history", "geography", "biology",
]

EXERCISE = [
    "walking", "running", "cycling", "skipping", "push-ups",
    "squats", "lunges", "plank", "yoga", "stretching",
    "dancing", "swimming", "badminton", "cricket", "football",
    "gym", "stairs", "jumping jacks", "sit-ups", "wall sit",
]

SKINCARE = [
    "face wash", "toner", "moisturizer", "sunscreen", "lip balm",
    "face pack", "scrub", "eye cream", "night cream", "aloe vera",
    "rose water", "cleanser", "face serum", "under eye gel", "clay mask",
    "sheet mask", "night serum", "face mist", "makeup removal", "hydrating serum",
]

BREAKFAST_FOODS = [
    "idli", "dosa", "poori", "pongal", "upma", "chapati", "idiyappam",
    "puttu", "oats", "vada", "kesari", "fruit salad", "grilled sandwich",
    "rava dosa", "masala dosa", "set dosa", "ven pongal", "lemon poha",
    "semiya upma", "curd rice",
]

LUNCH_FOODS = [
    "biryani", "curd rice", "lemon rice", "tomato rice", "sambar rice",
    "veg pulao", "chicken curry", "fish fry", "paneer butter masala",
    "fried rice", "noodles", "chapati", "parotta", "dosa", "idli",
    "vada", "pongal", "upma", "grilled sandwich", "fruit salad",
]

DINNER_FOODS = [
    "chapati", "parotta", "dosa", "idli", "upma", "curd rice",
    "lemon rice", "tomato rice", "veg pulao", "grilled sandwich",
    "fruit salad", "oats", "pongal", "poori", "idiyappam", "puttu",
    "sambar rice", "rava dosa", "set dosa", "semiya upma",
]

DAILY_CATEGORIES = [
    ("breakfast", BREAKFAST_FOODS,
     "Breakfast-ku {slot} try pannu da. Konjam protein and fruit add pannu, energy full day-ku irukkum."),
    ("lunch", LUNCH_FOODS,
     "{slot} okay da. Light-a saaptu, 10 minutes walk po, afternoon tired-a aagadhu."),
    ("dinner", DINNER_FOODS,
     "{slot} try pannu da. Sleep-ku 2 hours munnaadi saaptu, heavy-a irukkadhu."),
    ("snacks", SNACKS,
     "{slot} okay da, aana portion control pannu. Daily fried snack vendaam."),
    ("morning routine", MORNING_ACTIVITIES,
     "Morning-la {slot} add pannu da. 10 minutes pothum, day fresh-a aagum."),
    ("night routine", NIGHT_ROUTINE,
     "Night-la {slot} try pannu da. Sleep-ku 30 minutes munnaadi phone down pannu."),
    ("cleaning", CLEANING,
     "{slot} weekly once pannu da. Daily 15 minutes pothum, room clean-a irukkum."),
    ("laundry", LAUNDRY,
     "{slot} separate-a pannu da. Weekly twice pothum, clothes fresh-a irukkum."),
    ("budget", BUDGET,
     "{slot} ku monthly limit set pannu da. First expense track pannu, apram adjust pannalam."),
    ("shopping", SHOPPING,
     "{slot} buy pannumbothu budget check pannu da. Urgent-a illama na 2 days wait pannu."),
    ("travel packing", PACKING,
     "{slot} pack pannu da. Trip length-padi count pannu, extra weight vendaam."),
    ("study schedule", SUBJECTS,
     "{slot} ku 45 minutes focus + 10 minutes break try pannu da."),
    ("exercise", EXERCISE,
     "{slot} daily 20-30 minutes try pannu da. First warm-up, apram cool-down pannu."),
    ("skincare", SKINCARE,
     "{slot} routine-la add pannu da. Patch test pannu, allergic-a irundha stop pannu."),
]

DAILY_PROMPTS = [
    "{slot} pathi quick tip sollu da.",
    "{slot} epdi plan pannalam?",
    "Innikku {slot} try pannalama?",
    "{slot} ku best option enna?",
    "{slot} la enna careful-a irukkanum?",
    "{slot} ku oru simple tip sollu da.",
]

FOOD_PROMPTS = [
    "{slot} pathi quick tip sollu da.",
    "Innikku {slot} try pannalama?",
    "{slot} ku best option enna?",
    "{slot} la enna careful-a irukkanum?",
    "{slot} ku oru simple tip sollu da.",
    "Enakku {slot} venum da.",
]

STUDY_PROMPTS = [
    "{slot} padikka epdi plan pannalam?",
    "Innikku {slot} padikkalama?",
    "{slot} revise panna tip sollu da.",
    "{slot} exam-ku epdi prepare pannalam?",
    "{slot} la enna important da?",
    "{slot} ku oru simple study tip sollu da.",
]

DAILY_PROMPT_BANK = {
    "breakfast": FOOD_PROMPTS,
    "lunch": FOOD_PROMPTS,
    "dinner": FOOD_PROMPTS,
    "snacks": FOOD_PROMPTS,
    "morning routine": [
        "Morning-la {slot} epdi add pannalam?",
        "Innikku {slot} try pannalama?",
        "{slot} morning-la panna tip sollu da.",
        "{slot} ku best time enna?",
        "{slot} pathi konjam sollu da.",
        "Morning routine-la {slot} venum da.",
    ],
    "night routine": [
        "Night-la {slot} epdi add pannalam?",
        "Innikku {slot} try pannalama?",
        "{slot} night-la panna tip sollu da.",
        "Sleep-ku munnaadi {slot} pannalama?",
        "{slot} pathi konjam sollu da.",
        "Night routine-la {slot} venum da.",
    ],
    "cleaning": [
        "{slot} epdi clean pannalam?",
        "Innikku {slot} clean pannalama?",
        "{slot} clean panna tip sollu da.",
        "{slot} weekly once pothuma?",
        "{slot} clean pannumbothu enna use pannanum?",
        "En room {slot} clean pannanum da.",
    ],
    "laundry": [
        "{slot} epdi wash pannalam?",
        "Innikku {slot} wash pannalama?",
        "{slot} laundry tip sollu da.",
        "{slot} separate-a wash pannalama?",
        "{slot} dry aagumbothu enna careful?",
        "{slot} weekly twice pothuma?",
    ],
    "budget": [
        "{slot} ku monthly budget epdi set pannalam?",
        "{slot} expense epdi track pannalam?",
        "{slot} ku limit enna da?",
        "{slot} save panna tip sollu da.",
        "Enakku {slot} spend romba adhigam da.",
        "{slot} ku oru simple plan sollu da.",
    ],
    "shopping": [
        "{slot} buy pannalama da?",
        "{slot} ku best option enna?",
        "{slot} buy pannumbothu enna check pannanum?",
        "{slot} ku budget enna da?",
        "Innikku {slot} shopping pannalama?",
        "{slot} online-la buy pannalama?",
    ],
    "travel packing": [
        "{slot} pack pannalama da?",
        "{slot} epdi pack pannalam?",
        "{slot} pack panna tip sollu da.",
        "{slot} marandhuten da.",
        "{slot} ku evlo venum da?",
        "{slot} bag-la epdi veikkalam?",
    ],
    "study schedule": STUDY_PROMPTS,
    "exercise": [
        "{slot} daily pannalama da?",
        "{slot} epdi start pannalam?",
        "{slot} ku best time enna?",
        "{slot} pannumbothu enna careful?",
        "{slot} ku oru simple plan sollu da.",
        "Innikku {slot} try pannalama?",
    ],
    "skincare": [
        "{slot} use pannalama da?",
        "{slot} epdi use pannalam?",
        "{slot} ku best option enna?",
        "{slot} routine-la add pannalama?",
        "{slot} use pannumbothu enna careful?",
        "Enakku {slot} venum da.",
    ],
}


def tanglish_samples(limit: int):
    count = 0
    for topic in TANGLISH_TOPICS:
        for slot in topic["slots"]:
            for prompt in topic["prompts"]:
                yield text_sample(
                    prompt.format(slot=slot),
                    topic["reply"].format(slot=slot),
                )
                count += 1
                if count >= limit:
                    return


def daily_samples(limit: int):
    count = 0
    for name, slots, reply in DAILY_CATEGORIES:
        prompts = DAILY_PROMPT_BANK.get(name, DAILY_PROMPTS)
        for slot in slots:
            for prompt in prompts:
                yield text_sample(
                    prompt.format(slot=slot),
                    reply.format(slot=slot),
                )
                count += 1
                if count >= limit:
                    return


def tanglish_conversations(limit: int):
    count = 0
    for topic in TANGLISH_TOPICS:
        bank = TANGLISH_FOLLOWUPS[topic["name"]]
        for slot in topic["slots"]:
            for prompt in topic["prompts"]:
                yield make_conversation(
                    prompt.format(slot=slot),
                    topic["reply"].format(slot=slot),
                    bank,
                    count,
                )
                count += 1
                if count >= limit:
                    return


def daily_conversations(limit: int):
    count = 0
    for name, slots, reply in DAILY_CATEGORIES:
        bank = DAILY_FOLLOWUPS[name]
        prompts = DAILY_PROMPT_BANK.get(name, DAILY_PROMPTS)
        for slot in slots:
            for prompt in prompts:
                yield make_conversation(
                    prompt.format(slot=slot),
                    reply.format(slot=slot),
                    bank,
                    count,
                )
                count += 1
                if count >= limit:
                    return
