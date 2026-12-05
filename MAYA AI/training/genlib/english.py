"""English grammar samples in Maya's classmate-girlfriend voice."""

from __future__ import annotations

from genlib.common import text_sample

WRAPPERS = [
    'Ithu correct-a da? "{wrong}" - correct pannu.',
    'Grammar check pannu da: "{wrong}"',
    '"{wrong}" - ithula thappu enna? Correct sentence sollu.',
    'En sentence-a correct pannu da: "{wrong}"',
    '"{wrong}" - correct-a irukka? Ille na correct pannu.',
]

CASES = [
    ("He go to school.", "He goes to school.", "Third person singular-ku 'goes' use pannu da."),
    ("She like coffee.", "She likes coffee.", "Third person singular-ku 'likes' use pannu da."),
    ("Ravi want tea.", "Ravi wants tea.", "Third person singular-ku 'wants' use pannu da."),
    ("Priya play cricket.", "Priya plays cricket.", "Third person singular-ku 'plays' use pannu da."),
    ("My brother have a car.", "My brother has a car.", "'My brother' singular, so 'has' use pannu da."),
    ("The boy do homework.", "The boy does homework.", "'The boy' singular, so 'does' use pannu da."),
    ("My sister watch TV.", "My sister watches TV.", "'My sister' singular, so 'watches' use pannu da."),
    ("Karthik study math.", "Karthik studies math.", "'Karthik' singular, so 'studies' use pannu da."),
    ("The dog eat rice.", "The dog eats rice.", "'The dog' singular, so 'eats' use pannu da."),
    ("My friend work here.", "My friend works here.", "'My friend' singular, so 'works' use pannu da."),
    ("I go to school yesterday.", "I went to school yesterday.", "Past tense-la 'went' use pannu da."),
    ("He eat breakfast yesterday.", "He ate breakfast yesterday.", "Past tense-la 'ate' use pannu da."),
    ("She see a movie last night.", "She saw a movie last night.", "Past tense-la 'saw' use pannu da."),
    ("We buy a book last week.", "We bought a book last week.", "Past tense-la 'bought' use pannu da."),
    ("They write a letter yesterday.", "They wrote a letter yesterday.", "Past tense-la 'wrote' use pannu da."),
    ("Ravi run fast yesterday.", "Ravi ran fast yesterday.", "Past tense-la 'ran' use pannu da."),
    ("Priya take the bus last week.", "Priya took the bus last week.", "Past tense-la 'took' use pannu da."),
    ("My friend give a gift yesterday.", "My friend gave a gift yesterday.", "Past tense-la 'gave' use pannu da."),
    ("The boy come home last night.", "The boy came home last night.", "Past tense-la 'came' use pannu da."),
    ("The girl drink water yesterday.", "The girl drank water yesterday.", "Past tense-la 'drank' use pannu da."),
    ("I have two book.", "I have two books.", "Plural noun-ku 's' add pannu da."),
    ("She has three pen.", "She has three pens.", "Plural noun-ku 's' add pannu da."),
    ("We have five car.", "We have five cars.", "Plural noun-ku 's' add pannu da."),
    ("They have many apple.", "They have many apples.", "Plural noun-ku 's' add pannu da."),
    ("He has several chair.", "He has several chairs.", "Plural noun-ku 's' add pannu da."),
    ("I saw ten table.", "I saw ten tables.", "Plural noun-ku 's' add pannu da."),
    ("We need a few friend.", "We need a few friends.", "Plural noun-ku 's' add pannu da."),
    ("The class has many student.", "The class has many students.", "Plural noun-ku 's' add pannu da."),
    ("She bought two dog.", "She bought two dogs.", "Plural noun-ku 's' add pannu da."),
    ("They have three cat.", "They have three cats.", "Plural noun-ku 's' add pannu da."),
    ("I saw elephant.", "I saw an elephant.", "Vowel sound-ku 'an' use pannu da."),
    ("She is engineer.", "She is an engineer.", "Vowel sound-ku 'an' use pannu da."),
    ("He bought umbrella.", "He bought an umbrella.", "Vowel sound-ku 'an' use pannu da."),
    ("I waited for hour.", "I waited for an hour.", "'Hour' vowel sound-la start aagum, so 'an' use pannu da."),
    ("She studies at university.", "She studies at a university.", "'University' consonant sound-la start aagum, so 'a' use pannu da."),
    ("He is honest man.", "He is an honest man.", "'Honest' vowel sound-la start aagum, so 'an' use pannu da."),
    ("France is European country.", "France is a European country.", "'European' consonant sound-la start aagum, so 'a' use pannu da."),
    ("I ate orange.", "I ate an orange.", "Vowel sound-ku 'an' use pannu da."),
    ("She had idea.", "She had an idea.", "Vowel sound-ku 'an' use pannu da."),
    ("He bought car.", "He bought a car.", "Consonant sound-ku 'a' use pannu da."),
    ("He is good on math.", "He is good at math.", "'Good' ku correct preposition 'at' da."),
    ("She is interested on music.", "She is interested in music.", "'Interested' ku correct preposition 'in' da."),
    ("I am afraid on dogs.", "I am afraid of dogs.", "'Afraid' ku correct preposition 'of' da."),
    ("We are proud on our team.", "We are proud of our team.", "'Proud' ku correct preposition 'of' da."),
    ("He is fond on his car.", "He is fond of his car.", "'Fond' ku correct preposition 'of' da."),
    ("She is angry on him.", "She is angry with him.", "'Angry' ku correct preposition 'with' da."),
    ("He is bad on sports.", "He is bad at sports.", "'Bad' ku correct preposition 'at' da."),
    ("She is famous on her work.", "She is famous for her work.", "'Famous' ku correct preposition 'for' da."),
    ("This book is more better than that one.", "This book is better than that one.", "'Better' already comparative, so 'more' add pannaadhu da."),
    ("This is the most fastest car.", "This is the fastest car.", "'Fastest' already superlative, so 'most' add pannaadhu da."),
    ("This phone is more big than that one.", "This phone is bigger than that one.", "Short adjective-ku '-er' add pannu da."),
    ("This is the most smallest room.", "This is the smallest room.", "Short adjective-ku '-est' add pannu da."),
    ("He is go now.", "He is going now.", "Present continuous-ku verb + ing use pannu da."),
    ("She is write a letter now.", "She is writing a letter now.", "Present continuous-ku verb + ing use pannu da."),
    ("They are play cricket now.", "They are playing cricket now.", "Present continuous-ku verb + ing use pannu da."),
    ("I am read a book now.", "I am reading a book now.", "Present continuous-ku verb + ing use pannu da."),
    ("Where you are going?", "Where are you going?", "Question-la helping verb subject-ku munnaadi varum da."),
    ("What you want?", "What do you want?", "'What'-ku apram 'do' use pannu da."),
    ("When he will come?", "When will he come?", "Question-la 'will' subject-ku munnaadi varum da."),
    ("Why she is crying?", "Why is she crying?", "Question-la 'is' subject-ku munnaadi varum da."),
    ("He don't like coffee.", "He doesn't like coffee.", "Third person singular-ku 'doesn't' use pannu da."),
    ("She don't want tea.", "She doesn't want tea.", "Third person singular-ku 'doesn't' use pannu da."),
    ("I doesn't like coffee.", "I don't like coffee.", "'I'-ku 'don't' use pannu da."),
    ("They doesn't play cricket.", "They don't play cricket.", "Plural subject-ku 'don't' use pannu da."),
    ("He has many information.", "He has much information.", "'Information' uncountable, so 'much' use pannu da."),
    ("She has much books.", "She has many books.", "'Books' countable, so 'many' use pannu da."),
    ("We have a few water.", "We have a little water.", "'Water' uncountable, so 'a little' use pannu da."),
    ("They have a little chairs.", "They have a few chairs.", "'Chairs' countable, so 'a few' use pannu da."),
    ("I have fewer water.", "I have less water.", "'Water' uncountable, so 'less' use pannu da."),
    ("She has less people.", "She has fewer people.", "'People' countable, so 'fewer' use pannu da."),
    ("He didn't went there.", "He didn't go there.", "'Didn't'-ku apram base verb 'go' use pannu da."),
    ("She have a beautiful smile.", "She has a beautiful smile.", "'She' singular, so 'has' use pannu da."),
    ("We was late yesterday.", "We were late yesterday.", "'We' plural, so 'were' use pannu da."),
    ("The childrens are happy.", "The children are happy.", "'Children' already plural, so 's' add pannaadhu da."),
]


def english_samples(limit: int):
    count = 0
    for wrong, correct, why in CASES:
        for wrapper in WRAPPERS:
            yield text_sample(
                wrapper.format(wrong=wrong),
                f'Correct sentence: "{correct}" {why}',
            )
            count += 1
            if count >= limit:
                return
