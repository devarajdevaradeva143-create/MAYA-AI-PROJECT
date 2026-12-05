"""Memory samples: user states a fact, then Maya recalls only that fact."""

from __future__ import annotations

from genlib.common import (
    CITIES,
    COLORS,
    FOODS,
    HOBBIES,
    MOVIES,
    NAMES,
    PETS,
    SONGS,
    memory_sample,
)
from genlib.tanglish import SUBJECTS, TRAVEL

ATTRIBUTES = [
    {"label": "favorite color", "values": COLORS},
    {"label": "favorite food", "values": FOODS[:20]},
    {"label": "favorite movie", "values": MOVIES[:20]},
    {"label": "favorite song", "values": SONGS[:20]},
    {"label": "pet name", "values": PETS},
    {
        "label": "pet type",
        "values": [
            "cat", "dog", "parrot", "fish", "rabbit", "hamster", "turtle",
            "guinea pig", "cockatiel", "lovebird", "puppy", "kitten", "goldfish",
            "pigeon", "duck", "hen", "goat", "cow", "horse", "squirrel",
        ],
    },
    {
        "label": "birthday",
        "values": [
            "January 5", "February 14", "March 3", "April 18", "May 9",
            "June 21", "July 7", "August 12", "September 2", "October 26",
            "November 11", "December 24", "March 14", "July 9", "August 30",
            "September 19", "October 5", "November 22", "December 8", "January 26",
        ],
    },
    {"label": "hometown", "values": CITIES},
    {"label": "favorite subject", "values": SUBJECTS},
    {"label": "favorite hobby", "values": HOBBIES[:20]},
    {
        "label": "phone brand",
        "values": [
            "Samsung", "Apple", "OnePlus", "Xiaomi", "Realme", "Oppo", "Vivo",
            "Motorola", "Nothing", "Google Pixel", "Asus", "iQOO", "Poco",
            "Redmi", "Nokia", "Lava", "Infinix", "Tecno", "Honor", "Huawei",
        ],
    },
    {
        "label": "favorite drink",
        "values": [
            "coffee", "tea", "filter coffee", "green tea", "milk", "badam milk",
            "fruit juice", "orange juice", "lemon juice", "buttermilk",
            "coconut water", "water", "milkshake", "cold coffee", "hot chocolate",
            "sprite", "pepsi", "mango juice", "grape juice", "rose milk",
        ],
    },
    {
        "label": "favorite ice cream flavor",
        "values": [
            "vanilla", "chocolate", "strawberry", "mango", "butterscotch",
            "blackcurrant", "pistachio", "kulfi", "cookies and cream",
            "chocolate chip", "mint", "coffee", "caramel", "coconut", "almond",
            "rabri", "falooda", "cassata", "orange", "blueberry",
        ],
    },
    {
        "label": "favorite sport",
        "values": [
            "cricket", "football", "badminton", "tennis", "volleyball", "basketball",
            "kabaddi", "hockey", "chess", "carrom", "table tennis", "swimming",
            "running", "cycling", "skating", "boxing", "wrestling", "archery",
            "athletics", "handball",
        ],
    },
    {
        "label": "favorite cricketer",
        "values": [
            "Dhoni", "Kohli", "Rohit Sharma", "Sachin", "Dravid", "Kapil Dev",
            "Yuvraj", "Raina", "Ashwin", "Jadeja", "Bumrah", "Shami", "Siraj",
            "Hardik", "KL Rahul", "Gill", "Pant", "Sehwag", "Ganguly", "Kumble",
        ],
    },
    {
        "label": "favorite actor",
        "values": [
            "Vijay", "Ajith", "Rajinikanth", "Kamal Haasan", "Suriya", "Vikram",
            "Dhanush", "Sivakarthikeyan", "Vijay Sethupathi", "Karthi",
            "Jayam Ravi", "Vishal", "Arya", "Simbu", "Prashanth", "R. Madhavan",
            "Mammootty", "Mohanlal", "Allu Arjun", "Prabhas",
        ],
    },
    {
        "label": "favorite actress",
        "values": [
            "Nayanthara", "Samantha", "Trisha", "Keerthy Suresh", "Kajal Aggarwal",
            "Tamannaah", "Hansika", "Jyothika", "Simran", "Radhika",
            "Aishwarya Rai", "Deepika Padukone", "Alia Bhatt", "Anushka Shetty",
            "Rakul Preet", "Nivetha Thomas", "Aishwarya Rajesh", "Priya Anand",
            "Meera Jasmine", "Bhavana",
        ],
    },
    {"label": "dream travel place", "values": TRAVEL},
    {
        "label": "dream job",
        "values": [
            "software engineer", "doctor", "teacher", "lawyer", "IAS officer",
            "scientist", "designer", "data analyst", "professor", "journalist",
            "pilot", "architect", "chef", "photographer", "banker",
            "entrepreneur", "police officer", "nurse", "pharmacist", "content creator",
        ],
    },
    {
        "label": "favorite restaurant",
        "values": [
            "Anandhas", "Saravana Bhavan", "A2B", "Murugan Idli Shop", "Sangeetha",
            "Vasanta Bhavan", "Ponnusamy", "Dindigul Thalappakatti", "Barbeque Nation",
            "KFC", "Domino's", "Pizza Hut", "Burger King", "McDonald's", "Subway",
            "Cafe Coffee Day", "Starbucks", "Chai Kings", "Faasos", "Wow Momo",
        ],
    },
    {
        "label": "favorite street food",
        "values": [
            "pani puri", "bhel puri", "vada pav", "bajji", "bonda", "samosa",
            "cutlet", "momos", "fried rice", "noodles", "parotta", "dosa",
            "idli", "vada", "pongal", "sundal", "murukku", "mixture", "popcorn",
            "cotton candy",
        ],
    },
    {
        "label": "favorite app",
        "values": [
            "WhatsApp", "Instagram", "YouTube", "Spotify", "Google Maps", "Gmail",
            "Chrome", "Camera", "Gallery", "Calculator", "Calendar", "Notes",
            "Drive", "Telegram", "Discord", "Netflix", "Hotstar", "Zomato",
            "Swiggy", "PhonePe",
        ],
    },
    {
        "label": "favorite game",
        "values": [
            "chess", "carrom", "ludo", "cricket", "football", "badminton", "PUBG",
            "Free Fire", "Minecraft", "Roblox", "Candy Crush", "Temple Run",
            "Subway Surfers", "Among Us", "Valorant", "FIFA", "Asphalt",
            "Clash of Clans", "Pokemon Go", "Uno",
        ],
    },
    {
        "label": "favorite book",
        "values": [
            "Wings of Fire", "The Alchemist", "Harry Potter", "The Hobbit",
            "Rich Dad Poor Dad", "Atomic Habits", "Ikigai", "The Psychology of Money",
            "Sapiens", "The Fault in Our Stars", "Two States", "Ponniyin Selvan",
            "Silappathikaram", "Thirukkural", "The Da Vinci Code", "Angels and Demons",
            "The Kite Runner", "Life of Pi", "The Jungle Book", "Sherlock Holmes",
        ],
    },
    {
        "label": "favorite series",
        "values": [
            "Friends", "The Office", "Brooklyn Nine-Nine", "Stranger Things",
            "Money Heist", "Breaking Bad", "Game of Thrones", "Dark", "The Crown",
            "Sherlock", "Loki", "Wednesday", "Mirzapur", "Sacred Games", "Panchayat",
            "Family Man", "Aspirants", "Kota Factory", "The Big Bang Theory",
            "How I Met Your Mother",
        ],
    },
    {
        "label": "favorite cartoon",
        "values": [
            "Tom and Jerry", "Doraemon", "Shinchan", "Pokemon", "Ben 10",
            "Powerpuff Girls", "Dexter's Laboratory", "Johnny Bravo", "Scooby-Doo",
            "Mickey Mouse", "Donald Duck", "Popeye", "Chhota Bheem", "Motu Patlu",
            "Ninja Hattori", "Perman", "Dragon Ball Z", "Naruto", "Beyblade",
            "SpongeBob",
        ],
    },
    {
        "label": "favorite superhero",
        "values": [
            "Spider-Man", "Batman", "Superman", "Iron Man", "Captain America",
            "Thor", "Hulk", "Black Widow", "Doctor Strange", "Black Panther",
            "Wonder Woman", "Flash", "Aquaman", "Ant-Man", "Captain Marvel",
            "Deadpool", "Wolverine", "Cyclops", "Green Lantern", "Shazam",
        ],
    },
    {
        "label": "favorite festival",
        "values": [
            "Pongal", "Diwali", "Christmas", "New Year", "Tamil New Year", "Holi",
            "Onam", "Ugadi", "Navratri", "Dussehra", "Eid", "Ramzan",
            "Mahavir Jayanti", "Buddha Purnima", "Guru Purnima", "Raksha Bandhan",
            "Janmashtami", "Karthigai Deepam", "Aadi Perukku", "Chithirai Thiruvizha",
        ],
    },
    {
        "label": "favorite teacher",
        "values": [
            "Ramesh sir", "Priya ma'am", "Kumar sir", "Lakshmi ma'am", "Suresh sir",
            "Anitha ma'am", "Ganesh sir", "Meena ma'am", "Rajesh sir", "Kavitha ma'am",
            "Vijay sir", "Deepa ma'am", "Arun sir", "Nisha ma'am", "Karthik sir",
            "Revathi ma'am", "Manoj sir", "Sneha ma'am", "Hari sir", "Divya ma'am",
        ],
    },
    {"label": "best friend name", "values": NAMES},
    {
        "label": "college name",
        "values": [
            "Anna Arts College", "Government Arts College", "St. Joseph's College",
            "Loyola College", "Presidency College", "Madras Christian College",
            "Women's Christian College", "Ethiraj College", "Stella Maris College",
            "Hindu College", "Vivekananda College", "Ramakrishna Mission College",
            "PSG College", "Coimbatore Arts College", "Madurai Kamaraj College",
            "Bharathiar University", "Madras University", "Anna University",
            "IIT Madras", "NIT Trichy",
        ],
    },
    {
        "label": "department",
        "values": [
            "Computer Science", "Information Technology", "Electronics", "Electrical",
            "Mechanical", "Civil", "Chemical", "Biotechnology", "Commerce",
            "Economics", "English", "Tamil", "History", "Mathematics", "Physics",
            "Chemistry", "Botany", "Zoology", "Business Administration",
            "Visual Communication",
        ],
    },
    {
        "label": "bus route",
        "values": [
            "21G", "23C", "27B", "5E", "12A", "15B", "18D", "19C", "22A", "24B",
            "25G", "29C", "31A", "33B", "36D", "38E", "41C", "45A", "47B", "51G",
        ],
    },
    {
        "label": "favorite cafe",
        "values": [
            "Coffee Day", "Starbucks", "Chai Kings", "Cafe Coffee Day", "Barista",
            "Costa Coffee", "Third Wave Coffee", "Blue Tokai", "Chaayos",
            "The Coffee Club", "Cafe Mocha", "CCD", "Gloria Jean's", "Tim Hortons",
            "Dunkin' Donuts", "Krispy Kreme", "The Brew Room", "Writer's Cafe",
            "Amethyst", "Chamiers Cafe",
        ],
    },
    {
        "label": "favorite chocolate",
        "values": [
            "Dairy Milk", "KitKat", "Five Star", "Perk", "Munch", "Snickers", "Mars",
            "Bounty", "Twix", "Ferrero Rocher", "Lindt", "Toblerone", "Galaxy",
            "Bournville", "Silk", "Celebration", "Fudge", "Eclairs", "Gems",
            "Kinder Joy",
        ],
    },
    {
        "label": "favorite flower",
        "values": [
            "rose", "jasmine", "lily", "lotus", "sunflower", "hibiscus", "marigold",
            "orchid", "tulip", "daisy", "lavender", "chrysanthemum", "dahlia",
            "oleander", "bougainvillea", "crossandra", "tuberose", "periwinkle",
            "poppy", "bluebell",
        ],
    },
    {
        "label": "favorite animal",
        "values": [
            "dog", "cat", "rabbit", "parrot", "horse", "elephant", "tiger", "lion",
            "deer", "monkey", "panda", "penguin", "dolphin", "whale", "peacock",
            "squirrel", "turtle", "giraffe", "zebra", "koala",
        ],
    },
    {
        "label": "favorite perfume",
        "values": [
            "Fogg", "Wild Stone", "Engage", "Park Avenue", "Axe", "Nivea",
            "Yardley", "Davidoff", "Calvin Klein", "Hugo Boss", "Chanel", "Dior",
            "Gucci", "Versace", "Prada", "Armani", "Burberry", "Tom Ford",
            "Ralph Lauren", "Zara",
        ],
    },
    {
        "label": "favorite gift",
        "values": [
            "book", "watch", "flowers", "chocolate", "teddy bear", "headphones",
            "perfume", "photo frame", "handwritten letter", "bracelet", "necklace",
            "earrings", "bag", "shoes", "phone cover", "diary", "pen", "plant",
            "candle", "scarf",
        ],
    },
    {
        "label": "favorite place in college",
        "values": [
            "canteen", "library", "lab", "classroom", "playground", "auditorium",
            "parking", "garden", "bus stop", "stationery shop", "computer lab",
            "seminar hall", "sports room", "music room", "art room", "terrace",
            "corridor", "gate", "fountain", "reading room",
        ],
    },
]


def memory_samples(limit: int):
    count = 0
    for attribute in ATTRIBUTES:
        label = attribute["label"]
        for value in attribute["values"]:
            for variant in range(2):
                if variant == 0:
                    fact_user = f"En {label} {value} da."
                    fact_reply = f"Sari da, {value} dhaan un {label}. Note pannitten."
                    recall_user = f"En {label} enna da?"
                    recall_reply = f"{value} da."
                else:
                    fact_user = f"{value} dhaan en {label} da."
                    fact_reply = f"Okay da, {value} dhaan un {label}. Nyabagam irukkum."
                    recall_user = f"Naan un kitta sonna {label} enna da?"
                    recall_reply = f"Un {label} {value} da."
                yield memory_sample(
                    fact_user,
                    fact_reply,
                    recall_user,
                    recall_reply,
                )
                count += 1
                if count >= limit:
                    return

        first_value = attribute["values"][0]
        second_value = attribute["values"][1]
        yield memory_sample(
            f"En {label} enna da?",
            "Theriyala da, nee innum sonna illa. Sollu, note pannikiren.",
            f"En {label} {first_value} da.",
            f"Sari da, {first_value} dhaan un {label}. Note pannitten.",
        )
        count += 1
        if count >= limit:
            return
        yield memory_sample(
            f"Naan un kitta {label} sonna irukkena?",
            "Illa da, nee innum sollala. Sollu, note pannikiren.",
            f"En {label} {second_value} da.",
            f"Okay da, {second_value} dhaan un {label}. Nyabagam irukkum.",
        )
        count += 1
        if count >= limit:
            return
