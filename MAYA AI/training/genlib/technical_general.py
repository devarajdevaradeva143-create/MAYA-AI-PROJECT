"""Technical concept explanations and general knowledge samples."""

from __future__ import annotations

from genlib.common import text_sample

CONCEPTS = [
    {
        "term": "CPU",
        "definition": "CPU na Central Processing Unit da. Computer-oda main brain, ellam commands-a execute pannum.",
        "example": "Browser open pannum, app run pannum ellam CPU dhaan handle pannum.",
        "use_case": "General computing, app run pannum, OS control pannum.",
        "analogy": "CPU na office manager maadhiri da; ellam work-a coordinate pannum.",
    },
    {
        "term": "GPU",
        "definition": "GPU na Graphics Processing Unit da. Images, video, and parallel math-a fast-a handle pannum.",
        "example": "Games, video editing, AI training ellam GPU use aagum.",
        "use_case": "Gaming, 3D rendering, machine learning.",
        "analogy": "GPU na 1000 workers kooda irukkura team da; same work-a parallel-a pannuvanga.",
    },
    {
        "term": "NPU",
        "definition": "NPU na Neural Processing Unit da. AI calculations-ku special-a design pannina chip.",
        "example": "Qwen 4B model NPU-la run pannumbothu NPU use aagum.",
        "use_case": "On-device AI, local LLM, low-power inference.",
        "analogy": "NPU na AI-ku special-a train pannina worker da; math-ku fast-a iruppa.",
    },
    {
        "term": "RAM",
        "definition": "RAM na Random Access Memory da. Temporary fast memory, power off aana data poidum.",
        "example": "Browser tabs open-a irukkumbothu RAM use aagum.",
        "use_case": "Running apps, multitasking, temporary data.",
        "analogy": "RAM na study table maadhiri da; ippo use panra books-a veikkalam, aana table clear pannina poidum.",
    },
    {
        "term": "SSD",
        "definition": "SSD na Solid State Drive da. Permanent storage, files safe-a irukkum.",
        "example": "Photos, documents, OS ellam SSD-la store aagum.",
        "use_case": "Fast boot, file storage, app install.",
        "analogy": "SSD na almirah maadhiri da; files permanent-a veikkalam.",
    },
    {
        "term": "API",
        "definition": "API na Application Programming Interface da. Rendu software-a connect panna use panra bridge.",
        "example": "Weather app weather data-a API moolam eduthukkum.",
        "use_case": "App integration, data sharing, services connect pannum.",
        "analogy": "API na restaurant waiter maadhiri da; nee order sollu, ava kitchen-la convey pannuva.",
    },
    {
        "term": "JSON",
        "definition": "JSON na JavaScript Object Notation da. Data-a key-value format-la store panna use aagum.",
        "example": '{"name": "Maya", "age": 21} ithu oru JSON example.',
        "use_case": "API data, config files, web data exchange.",
        "analogy": "JSON na labeled box maadhiri da; each item-ku name and value irukkum.",
    },
    {
        "term": "HTTP",
        "definition": "HTTP na HyperText Transfer Protocol da. Browser and server data exchange panna use aagum.",
        "example": "Website open pannumbothu browser server-kitta HTTP request anuppum.",
        "use_case": "Web browsing, API calls, data transfer.",
        "analogy": "HTTP na postman maadhiri da; request anuppi, reply kondu varum.",
    },
    {
        "term": "DNS",
        "definition": "DNS na Domain Name System da. Website name-a IP address-a convert pannum.",
        "example": "google.com nu type pannina DNS adha IP address-a maathum.",
        "use_case": "Website access, domain resolution.",
        "analogy": "DNS na phone contacts maadhiri da; name paathu number kandupidikkum.",
    },
    {
        "term": "VPN",
        "definition": "VPN na Virtual Private Network da. Internet-la private-a, secure-a connect panna use aagum.",
        "example": "Public Wi-Fi-la VPN on pannina traffic encrypt aagum.",
        "use_case": "Privacy, secure remote access, geo-restricted content.",
        "analogy": "VPN na private tunnel maadhiri da; un data-a safe-a anuppum.",
    },
    {
        "term": "Database",
        "definition": "Database na structured data store panna use aagum. SQL and NoSQL nu types irukku.",
        "example": "College student records-a database-la store pannalam.",
        "use_case": "User data, records, transactions, inventory.",
        "analogy": "Database na digital almirah da; rows and columns-a organize pannirukkum.",
    },
    {
        "term": "Cache",
        "definition": "Cache na temporary fast memory da. Same data-a quick-a access panna use aagum.",
        "example": "Browser website images-a cache-la vechukkum.",
        "use_case": "Speed up loading, reduce repeated work.",
        "analogy": "Cache na un pocket-la vechukkura notes maadhiri da; quick-a eduthukkalam.",
    },
    {
        "term": "Git",
        "definition": "Git na version control system da. Code changes track panna, team kooda work panna use aagum.",
        "example": "Code change pannina commit pannu, branch create pannu, apram merge pannu.",
        "use_case": "Software development, collaboration, code history.",
        "analogy": "Git na time machine maadhiri da; old code version-a thirumba paakalam.",
    },
    {
        "term": "Docker",
        "definition": "Docker na container platform da. App-a dependencies kooda package panni ellakkum run pannalam.",
        "example": "Python app-a Docker image-a build pannina vera laptop-lum same-a run aagum.",
        "use_case": "Deployment, testing, consistent environment.",
        "analogy": "Docker na lunch box maadhiri da; food and spoon ellam same box-la irukkum.",
    },
    {
        "term": "OS",
        "definition": "OS na Operating System da. Hardware and apps-a manage pannum main software.",
        "example": "Windows, Linux, macOS ellam OS examples.",
        "use_case": "File management, process control, user interface.",
        "analogy": "OS na school principal maadhiri da; ellam organize pannum.",
    },
    {
        "term": "Compiler",
        "definition": "Compiler na source code-a machine code-a convert pannum software da.",
        "example": "C program-a compile pannina .exe file create aagum.",
        "use_case": "C, C++, Rust programs run panna.",
        "analogy": "Compiler na translator maadhiri da; English-a machine language-a maathum.",
    },
    {
        "term": "Encryption",
        "definition": "Encryption na data-a secret code-a maathum process da. Key illama read panna mudiyadhu.",
        "example": "WhatsApp messages end-to-end encryption use pannum.",
        "use_case": "Secure communication, password storage, data protection.",
        "analogy": "Encryption na lock box maadhiri da; key irundha mattum open panna mudiyum.",
    },
    {
        "term": "Firewall",
        "definition": "Firewall na network traffic-a filter pannum security system da.",
        "example": "Unknown app internet access panna firewall block pannum.",
        "use_case": "Network security, blocking malicious traffic.",
        "analogy": "Firewall na security guard maadhiri da; yaaru ulla varalam nu check pannum.",
    },
    {
        "term": "Load balancer",
        "definition": "Load balancer na incoming traffic-a multiple servers-ku split pannum system da.",
        "example": "Website-ku neraya users vandha load balancer traffic-a distribute pannum.",
        "use_case": "High traffic websites, reliability, scaling.",
        "analogy": "Load balancer na supermarket queue manager maadhiri da; ellam counter-ku equal-a anuppum.",
    },
    {
        "term": "LLM",
        "definition": "LLM na Large Language Model da. Text understand panni generate panna train pannina AI model.",
        "example": "Qwen, Llama, GPT ellam LLM examples.",
        "use_case": "Chat, coding help, summarization, translation.",
        "analogy": "LLM na romba books padichina student maadhiri da; pattern paathu answer sollum.",
    },
]

QUESTION_TEMPLATES = [
    "{term} na enna? Simple-a sollu.",
    "{term} ku oru example kudu.",
    "{term} eppo use pannuvom?",
    "{term} beginner-ku epdi explain pannalam?",
]

ANSWER_TEMPLATES = [
    [
        "{definition}",
        "{definition} Example: {example}",
        "{definition} Use case: {use_case}",
        "{definition} Analogy: {analogy}",
        "Simple-a: {definition} Beginner-ku ithu pothum da.",
        "{definition} Ithu dhaan da simple answer.",
    ],
    [
        "Example: {example} Ithu dhaan da.",
        "{example} Ithu {term} ku simple example da.",
        "{example} Real-life-la ithu {use_case}",
        "Analogy: {analogy}",
        "{example} Ithu beginner-ku easy example da.",
        "Example: {example} Ithu pothum da.",
    ],
    [
        "Use case: {use_case} Ithu common da.",
        "{use_case} Ithu {term} common use da.",
        "{use_case} Example: {example} Ithu pothum da.",
        "Analogy: {analogy}",
        "Beginner-ku: {use_case} Ithu pothum da.",
        "Use case: {use_case} Simple-a ithu dhaan da.",
    ],
    [
        "{definition} Simple-a ithu dhaan da.",
        "Analogy: {analogy}",
        "{definition} Example: {example}",
        "Beginner-ku: {definition} Apram {example}",
        "{definition} Use case: {use_case}",
        "{definition} Beginner-ku ithu clear-a irukkum da.",
    ],
]


def technical_samples(limit: int):
    count = 0
    for concept in CONCEPTS:
        for q_index, question in enumerate(QUESTION_TEMPLATES):
            for answer in ANSWER_TEMPLATES[q_index]:
                yield text_sample(
                    question.format(term=concept["term"]),
                    answer.format(**concept),
                )
                count += 1
                if count >= limit:
                    return


FACTS = [
    ("India capital enna?", "India capital New Delhi da."),
    ("Tamil Nadu capital enna?", "Tamil Nadu capital Chennai da."),
    ("France capital enna?", "France capital Paris da."),
    ("Japan capital enna?", "Japan capital Tokyo da."),
    ("Australia capital enna?", "Australia capital Canberra da."),
    ("Canada capital enna?", "Canada capital Ottawa da."),
    ("Germany capital enna?", "Germany capital Berlin da."),
    ("Italy capital enna?", "Italy capital Rome da."),
    ("Spain capital enna?", "Spain capital Madrid da."),
    ("Brazil capital enna?", "Brazil capital Brasilia da."),
    ("Japan currency enna?", "Japan currency Yen da."),
    ("India currency enna?", "India currency Indian Rupee da."),
    ("USA currency enna?", "USA currency US Dollar da."),
    ("UK currency enna?", "UK currency Pound Sterling da."),
    ("France currency enna?", "France currency Euro da."),
    ("Germany currency enna?", "Germany currency Euro da."),
    ("Italy currency enna?", "Italy currency Euro da."),
    ("China currency enna?", "China currency Yuan da."),
    ("Russia currency enna?", "Russia currency Ruble da."),
    ("Saudi Arabia currency enna?", "Saudi Arabia currency Riyal da."),
    ("India-la evlo states irukku?", "India-la 28 states irukku da."),
    ("Tamil Nadu-la evlo districts irukku?", "Tamil Nadu-la 38 districts irukku da."),
    ("India national bird enna?", "India national bird peacock da."),
    ("India national animal enna?", "India national animal tiger da."),
    ("India national flower enna?", "India national flower lotus da."),
    ("India national fruit enna?", "India national fruit mango da."),
    ("India national river enna?", "India national river Ganga da."),
    ("World-la largest ocean enna?", "World-la largest ocean Pacific Ocean da."),
    ("World-la largest continent enna?", "World-la largest continent Asia da."),
    ("World-la largest hot desert enna?", "World-la largest hot desert Sahara da."),
    ("World-la highest mountain enna?", "World-la highest mountain Mount Everest da."),
    ("India-la longest river enna?", "India-la longest river Ganga da."),
    ("Earth-oda satellite enna?", "Earth-oda satellite Moon da."),
    ("Sun-ku closest planet enna?", "Sun-ku closest planet Mercury da."),
    ("Largest planet enna?", "Largest planet Jupiter da."),
    ("Red planet enna?", "Red planet Mars da."),
    ("Adult human body-la evlo bones irukku?", "Adult human body-la 206 bones irukku da."),
    ("Adult human-ku evlo teeth irukku?", "Adult human-ku 32 teeth irukku da."),
    ("Human heart-la evlo chambers irukku?", "Human heart-la 4 chambers irukku da."),
    ("Human body-la largest organ enna?", "Human body-la largest organ skin da."),
    ("Human body-la smallest bone enna?", "Human body-la smallest bone stapes da."),
    ("Father of modern computer yaaru?", "Father of modern computer Charles Babbage da."),
    ("Python father yaaru?", "Python father Guido van Rossum da."),
    ("C language father yaaru?", "C language father Dennis Ritchie da."),
    ("Java father yaaru?", "Java father James Gosling da."),
    ("First computer programmer yaaru?", "First computer programmer Ada Lovelace da."),
    ("WWW inventor yaaru?", "WWW inventor Tim Berners-Lee da."),
    ("First man on Moon yaaru?", "First man on Moon Neil Armstrong da."),
    ("First Indian in space yaaru?", "First Indian in space Rakesh Sharma da."),
    ("First Indian woman in space yaaru?", "First Indian woman in space Kalpana Chawla da."),
    ("Light speed evlo?", "Light speed 3 x 10^8 m/s da."),
    ("Sound speed in air evlo?", "Sound speed in air roughly 343 m/s da."),
    ("Water boiling point enna?", "Water boiling point 100 degree Celsius da."),
    ("Water freezing point enna?", "Water freezing point 0 degree Celsius da."),
    ("Force formula enna?", "Force = mass x acceleration da."),
    ("Ohm's law enna?", "Ohm's law V = I x R da."),
    ("Photosynthesis-la enna gas use aagum?", "Photosynthesis-la carbon dioxide use aagum da."),
    ("Smallest prime number enna?", "Smallest prime number 2 da."),
    ("Largest mammal enna?", "Largest mammal blue whale da."),
    ("Fastest land animal enna?", "Fastest land animal cheetah da."),
    ("2023 Cricket World Cup winner yaaru?", "2023 Cricket World Cup winner Australia da."),
    ("2024 T20 Cricket World Cup winner yaaru?", "2024 T20 Cricket World Cup winner India da."),
]

GENERAL_WRAPPERS = [
    "{q}",
    "Konjam sollu da: {q}",
    "Enakku theriyanum: {q}",
    "Quiz: {q}",
    "{q} Answer sollu da.",
    "Sollu da: {q}",
]


def general_samples(limit: int):
    count = 0
    for question, answer in FACTS:
        for wrapper in GENERAL_WRAPPERS:
            yield text_sample(wrapper.format(q=question), answer)
            count += 1
            if count >= limit:
                return
