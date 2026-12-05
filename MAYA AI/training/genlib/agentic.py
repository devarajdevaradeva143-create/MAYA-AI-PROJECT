"""Short practical plans in Maya's classmate-girlfriend voice."""

from __future__ import annotations

from genlib.common import text_sample

SCENARIOS = [
    {
        "topic": "exam study",
        "steps": [
            "Syllabus-a first small parts-a split pannu.",
            "Daily 45 minutes focus + 10 minutes break.",
            "Easy topic-la start pannu, apram hard topic.",
            "Weekly once mock test ezhuthu.",
            "Night-la 10 minutes revision pannu.",
        ],
    },
    {
        "topic": "weekly revision",
        "steps": [
            "Monday-la weekly target list podu.",
            "Daily 30 minutes old topics revise pannu.",
            "Wednesday-la weak topic-a repeat pannu.",
            "Saturday-la mock test ezhuthu.",
            "Sunday-la mistakes-a notes-la ezhuthu.",
        ],
    },
    {
        "topic": "college project",
        "steps": [
            "Project-a small modules-a split pannu.",
            "First module-ku deadline set pannu.",
            "Daily 1 hour work pannu.",
            "Weekly once progress check pannu.",
            "Final demo-ku 2 days buffer vei.",
        ],
    },
    {
        "topic": "morning routine",
        "steps": [
            "Alarm-a same time-la vechuko.",
            "Ezhundhadhum water kudi.",
            "Face wash + 10 minutes stretch.",
            "Breakfast-a simple-a plan pannu.",
            "Phone-a 30 minutes thalli vei.",
        ],
    },
    {
        "topic": "weekend trip",
        "steps": [
            "Place and budget first fix pannu.",
            "Two days-ku small itinerary podu.",
            "Train illa bus ticket book pannu.",
            "Charger, medicine, and clothes pack pannu.",
            "Return time-ku buffer vei.",
        ],
    },
    {
        "topic": "monthly budget",
        "steps": [
            "Monthly income-a note pannu.",
            "Rent, food, and travel-ku limit set pannu.",
            "20% savings-a first separate pannu.",
            "Daily expense track pannu.",
            "Weekend-la budget review pannu.",
        ],
    },
    {
        "topic": "fitness",
        "steps": [
            "Week 1-la daily 20 minutes walk.",
            "Week 2-la light stretching add pannu.",
            "Week 3-la body weight exercise start pannu.",
            "Weekly once rest day eduthuko.",
            "Water and sleep-a maintain pannu.",
        ],
    },
    {
        "topic": "placement preparation",
        "steps": [
            "Resume-a first update pannu.",
            "Daily 30 minutes aptitude practice.",
            "Week-ku 2 coding problems solve pannu.",
            "Weekly once mock interview pannu.",
            "Company list-a prepare pannu.",
        ],
    },
    {
        "topic": "room cleaning",
        "steps": [
            "First table and shelf-a clean pannu.",
            "Clothes-a separate-a sort pannu.",
            "Daily 15 minutes clean pannu.",
            "Weekly once deep clean pannu.",
            "Clean pannina apram items-a place-la vei.",
        ],
    },
    {
        "topic": "guest cooking",
        "steps": [
            "Guest count-a first note pannu.",
            "Simple 3 dish menu fix pannu.",
            "Ingredients-a previous day buy pannu.",
            "Cooking-a 2 hours munnaadi start pannu.",
            "Serve panna 30 minutes buffer vei.",
        ],
    },
    {
        "topic": "birthday party",
        "steps": [
            "Date, place, and guest list fix pannu.",
            "Budget-a small groups-a split pannu.",
            "Cake and snacks order pannu.",
            "Decoration-ku 1 hour buffer vei.",
            "Photos-ku oru friend-a assign pannu.",
        ],
    },
    {
        "topic": "hostel move",
        "steps": [
            "Essential items list podu.",
            "Clothes and documents-a first pack pannu.",
            "Electronics-a separate bag-la vei.",
            "Move panna 1 day munnaadi room check pannu.",
            "First week-ku food and medicine ready vaithuko.",
        ],
    },
    {
        "topic": "Python learning",
        "steps": [
            "Daily 30 minutes Python basics padichuko.",
            "Variables, loops, and functions first.",
            "Daily 1 small program ezhuthu.",
            "Week-ku 2 problems solve pannu.",
            "Mini project one month-la start pannu.",
        ],
    },
    {
        "topic": "portfolio building",
        "steps": [
            "3 best projects-a select pannu.",
            "Each project-ku short description ezhuthu.",
            "GitHub link and live demo add pannu.",
            "Simple portfolio page create pannu.",
            "Weekly once update pannu.",
        ],
    },
    {
        "topic": "resume update",
        "steps": [
            "Contact and education first update pannu.",
            "Projects-a action words-la ezhuthu.",
            "Skills-a job role-padi match pannu.",
            "One page-la mattum keep pannu.",
            "Friend kitta review kudu.",
        ],
    },
    {
        "topic": "interview preparation",
        "steps": [
            "Company and role-a first research pannu.",
            "Common questions-ku answers prepare pannu.",
            "Daily 20 minutes mock interview pannu.",
            "Project stories-a STAR format-la ezhuthu.",
            "Interview day-ku documents ready vei.",
        ],
    },
    {
        "topic": "sleep schedule",
        "steps": [
            "Same bedtime and wake time fix pannu.",
            "Sleep-ku 30 minutes munnaadi phone down.",
            "Coffee-a evening-la avoid pannu.",
            "Room-a cool and dark-a vei.",
            "Weekend-lum same time maintain pannu.",
        ],
    },
    {
        "topic": "phone storage cleaning",
        "steps": [
            "Photos and videos-a first backup pannu.",
            "Duplicate files-a delete pannu.",
            "Unused apps-a uninstall pannu.",
            "Cache-a clear pannu.",
            "Weekly once storage check pannu.",
        ],
    },
    {
        "topic": "laptop backup",
        "steps": [
            "Important folders-a first list podu.",
            "External drive illa cloud-ku copy pannu.",
            "Photos and documents-a separate-a backup pannu.",
            "Monthly once backup update pannu.",
            "Restore test one time pannu.",
        ],
    },
    {
        "topic": "presentation preparation",
        "steps": [
            "Topic-a 3 main points-a split pannu.",
            "Slides-a simple-a 10 slides-la keep pannu.",
            "Daily once loud-a practice pannu.",
            "Friend kitta mock presentation kudu.",
            "Questions-ku answers prepare pannu.",
        ],
    },
    {
        "topic": "college fest event",
        "steps": [
            "Event date and budget first fix pannu.",
            "Team-a 4 groups-a split pannu.",
            "Sponsors and permission-a early apply pannu.",
            "Weekly once progress meeting pannu.",
            "Event day-ku 2 hours buffer vei.",
        ],
    },
    {
        "topic": "group project",
        "steps": [
            "Work-a equal parts-a split pannu.",
            "Each member-ku deadline set pannu.",
            "Weekly once sync meeting pannu.",
            "GitHub-la code share pannu.",
            "Final submission-ku 2 days buffer vei.",
        ],
    },
    {
        "topic": "gym beginner plan",
        "steps": [
            "Week 1-la 3 days light workout.",
            "Warm-up and cool-down pannaadha.",
            "Week 2-la weight konjam increase pannu.",
            "Protein and water-a maintain pannu.",
            "Weekly once rest day eduthuko.",
        ],
    },
    {
        "topic": "healthy eating",
        "steps": [
            "Daily 3 meals + 2 snacks-a plan pannu.",
            "Plate-la half vegetables add pannu.",
            "Fried snacks-a week-ku once mattum.",
            "Water-a 2 litres target pannu.",
            "Weekly once grocery list prepare pannu.",
        ],
    },
    {
        "topic": "commute time management",
        "steps": [
            "Daily travel time-a first note pannu.",
            "Bus illa train-ku 10 minutes early start pannu.",
            "Commute-la podcast illa notes listen pannu.",
            "Peak hour-a avoid panna try pannu.",
            "Weekly once route check pannu.",
        ],
    },
    {
        "topic": "daily schedule",
        "steps": [
            "Morning-ku 3 important tasks list podu.",
            "Calendar-la time blocks podu.",
            "Phone notifications-a off pannu.",
            "Evening-la 10 minutes review pannu.",
            "Night-ku next day plan ezhuthu.",
        ],
    },
    {
        "topic": "research paper",
        "steps": [
            "Topic-a narrow-a first fix pannu.",
            "10 relevant papers-a collect pannu.",
            "Notes-a theme-wise organize pannu.",
            "Weekly once draft section ezhuthu.",
            "Final proofreading-ku 2 days vei.",
        ],
    },
    {
        "topic": "YouTube channel starting",
        "steps": [
            "Channel niche-a first decide pannu.",
            "First 5 video ideas-a list podu.",
            "Simple camera and mic setup pannu.",
            "Weekly once video upload pannu.",
            "Comments-a daily 10 minutes reply pannu.",
        ],
    },
    {
        "topic": "freelance starting",
        "steps": [
            "Skill and service-a first fix pannu.",
            "3 sample works-a portfolio-la podu.",
            "Freelance profile-a create pannu.",
            "Daily 5 proposals anuppu.",
            "First client-ku small project-la start pannu.",
        ],
    },
    {
        "topic": "savings",
        "steps": [
            "Monthly income-a first note pannu.",
            "20% savings-a separate account-la podu.",
            "Emergency fund-ku 3 months target pannu.",
            "Weekly once expense review pannu.",
            "Big purchase-ku 2 days wait pannu.",
        ],
    },
]

PHRASINGS = [
    "{topic} ku oru plan sollu da.",
    "{topic} epdi start pannalam?",
    "Enakku {topic} plan venum da.",
    "{topic} ku 5 step plan kudu.",
    "{topic} epdi handle pannalam da?",
    "{topic} ku simple plan sollu.",
    "Naan {topic} start pannanum, enna pannalam?",
    "{topic} ku weekly plan kudu da.",
    "{topic} epdi plan panna best?",
    "Enakku {topic} pathi step-by-step sollu.",
    "{topic} ku oru practical plan venum.",
    "{topic} start panna first enna pannanum?",
    "{topic} ku time table sollu da.",
    "{topic} ku plan ready pannu.",
    "{topic} epdi mudikkalam da?",
]


def agentic_samples(limit: int):
    count = 0
    for scenario in SCENARIOS:
        for phrasing in PHRASINGS:
            steps = "\n".join(
                f"{number}) {step}"
                for number, step in enumerate(scenario["steps"], start=1)
            )
            yield text_sample(
                phrasing.format(topic=scenario["topic"]),
                f"Sari da, ithu simple plan:\n{steps}",
            )
            count += 1
            if count >= limit:
                return
