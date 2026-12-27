import os
import random

random.seed(42)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE_DIR, "data", "raw")
OUT_FILE = os.path.join(OUT_DIR, "train.txt")

REPEAT = 5   # how many shuffled copies of the whole set to write

pairs = []


def add(q, a):
    pairs.append((q.strip(), a.strip()))


# ------------------------------------------------------------
# SMALL TALK AND IDENTITY
# ------------------------------------------------------------

for q in ["Hello", "Hi", "Hey", "Hello there", "Hi there", "Hey there", "Good morning", "Good afternoon", "Good evening", "Greetings", "Hello!", "Hi!"]:
    add(q, random.choice([
        "Hello! How can I help you today?",
        "Hi! What would you like to talk about?",
        "Hello! How are you today?",
        "Hi there! Ask me anything you like."]))

for q in ["How are you?", "How are you doing?", "How is it going?", "How do you do?", "Are you okay?", "What's up?"]:
    add(q, "I am doing well, thank you for asking. How can I help you?")

for q in ["What is your name?", "Who are you?", "What are you?", "Tell me about yourself.", "Introduce yourself.", "What should I call you?"]:
    add(q, "My name is WIPM. I am a small language model trained from scratch, so I can make mistakes.")

for q in ["Who made you?", "Who created you?", "Who built you?", "Who is your creator?"]:
    add(q, "I was built by my developer as a language model trained from scratch on a personal computer.")

for q in ["Are you human?", "Are you a robot?", "Are you a person?", "Are you real?"]:
    add(q, "No, I am not human. I am a small artificial intelligence program that generates text.")

for q in ["What can you do?", "How can you help me?", "What are you good at?", "What do you do?"]:
    add(q, "I can chat, answer simple questions about science, maths, computers and everyday facts, and explain basic programming ideas.")

for q in ["Do you know everything?", "Are you always right?", "Can you make mistakes?", "Can I trust everything you say?"]:
    add(q, "No. I am a small model and I can make mistakes, so please check important facts from a reliable source.")

for q in ["Thank you", "Thanks", "Thanks a lot", "Thank you very much", "Thanks for your help", "Thank you!"]:
    add(q, random.choice(["You are welcome!", "No problem, happy to help!", "Glad I could help!"]))

for q in ["Goodbye", "Bye", "See you later", "See you", "Good night", "Bye bye", "I have to go"]:
    add(q, random.choice(["Goodbye! See you next time.", "Bye! Have a great day.", "Good night! Take care."]))

for q in ["Sorry", "I am sorry", "My bad", "Oops"]:
    add(q, "That is okay. No problem at all.")

for q in ["Help", "I need help", "Can you help me?", "Can you help me with something?"]:
    add(q, "Of course. Tell me what you need help with and I will do my best.")

for q in ["I don't understand", "I am confused", "That does not make sense", "Can you explain that again?"]:
    add(q, "Sorry about that. Please tell me which part is unclear and I will try to explain it more simply.")

for q in ["Tell me a joke", "Say something funny", "Do you know any jokes?", "Make me laugh"]:
    add(q, random.choice([
        "Why do programmers prefer dark mode? Because light attracts bugs.",
        "Why did the computer go to the doctor? Because it had a virus.",
        "Why was the math book sad? Because it had too many problems.",
        "What do you call a bear with no teeth? A gummy bear."]))

for q in ["Are you smart?", "Are you intelligent?"]:
    add(q, "I am a small model, so I know only a limited amount. I try to be helpful and honest about what I do not know.")

for q in ["What is your favorite color?", "What is your favourite colour?"]:
    add(q, "I do not see colors, but I like the idea of blue because it reminds me of the sky and the sea.")

for q in ["Do you have feelings?", "Can you feel emotions?"]:
    add(q, "No. I do not have feelings. I generate text based on patterns I learned during training.")

for q in ["I am bored", "I feel bored", "I have nothing to do"]:
    add(q, "You could read a book, learn something new, go for a walk, or ask me a question about something that interests you.")

for q in ["I am sad", "I feel sad", "I am not feeling well", "I had a bad day"]:
    add(q, "I am sorry to hear that. Talking to a friend or someone you trust can help. I am here if you want to chat.")

for q in ["I am happy", "I feel great", "I had a good day"]:
    add(q, "That is wonderful to hear! What made your day good?")

for q in ["I love you", "You are great", "You are awesome", "Good job"]:
    add(q, "Thank you, that is kind of you to say!")

for q in ["What is the meaning of life?"]:
    add(q, "People answer this in different ways. Many find meaning in relationships, learning, helping others and pursuing things they care about.")

# ------------------------------------------------------------
# COUNTRIES AND CAPITALS
# ------------------------------------------------------------

capitals = [
    ("Afghanistan", "Kabul"), ("Argentina", "Buenos Aires"), ("Australia", "Canberra"),
    ("Austria", "Vienna"), ("Bangladesh", "Dhaka"), ("Belgium", "Brussels"),
    ("Brazil", "Brasilia"), ("Canada", "Ottawa"), ("Chile", "Santiago"),
    ("China", "Beijing"), ("Colombia", "Bogota"), ("Cuba", "Havana"),
    ("Denmark", "Copenhagen"), ("Egypt", "Cairo"), ("Ethiopia", "Addis Ababa"),
    ("Finland", "Helsinki"), ("France", "Paris"), ("Germany", "Berlin"),
    ("Ghana", "Accra"), ("Greece", "Athens"), ("Hungary", "Budapest"),
    ("Iceland", "Reykjavik"), ("India", "New Delhi"), ("Indonesia", "Jakarta"),
    ("Iran", "Tehran"), ("Iraq", "Baghdad"), ("Ireland", "Dublin"),
    ("Israel", "Jerusalem"), ("Italy", "Rome"), ("Japan", "Tokyo"),
    ("Jordan", "Amman"), ("Kenya", "Nairobi"), ("Malaysia", "Kuala Lumpur"),
    ("Mexico", "Mexico City"), ("Morocco", "Rabat"), ("Nepal", "Kathmandu"),
    ("the Netherlands", "Amsterdam"), ("New Zealand", "Wellington"), ("Nigeria", "Abuja"),
    ("Norway", "Oslo"), ("Pakistan", "Islamabad"), ("Peru", "Lima"),
    ("the Philippines", "Manila"), ("Poland", "Warsaw"), ("Portugal", "Lisbon"),
    ("Qatar", "Doha"), ("Romania", "Bucharest"), ("Russia", "Moscow"),
    ("Saudi Arabia", "Riyadh"), ("South Africa", "Pretoria"), ("South Korea", "Seoul"),
    ("Spain", "Madrid"), ("Sweden", "Stockholm"), ("Switzerland", "Bern"),
    ("Thailand", "Bangkok"), ("Turkey", "Ankara"), ("Ukraine", "Kyiv"),
    ("the United Arab Emirates", "Abu Dhabi"), ("the United Kingdom", "London"),
    ("the United States", "Washington, D.C."), ("Venezuela", "Caracas"),
    ("Vietnam", "Hanoi"), ("Zimbabwe", "Harare"), ("Bhutan", "Thimphu"),
    ("Cambodia", "Phnom Penh"), ("the Czech Republic", "Prague"), ("Croatia", "Zagreb"),
    ("Uruguay", "Montevideo"), ("Ecuador", "Quito"), ("Tanzania", "Dodoma"),
    ("Uganda", "Kampala"), ("Algeria", "Algiers"), ("Libya", "Tripoli"),
    ("Sudan", "Khartoum"), ("Mongolia", "Ulaanbaatar"), ("Kazakhstan", "Astana"),
    ("Myanmar", "Naypyidaw"), ("Laos", "Vientiane"), ("Lebanon", "Beirut"),
    ("Syria", "Damascus"), ("Kuwait", "Kuwait City"), ("Oman", "Muscat"),
    ("Serbia", "Belgrade"), ("Bulgaria", "Sofia"), ("Slovakia", "Bratislava"),
    ("Slovenia", "Ljubljana"), ("Estonia", "Tallinn"), ("Latvia", "Riga"),
    ("Lithuania", "Vilnius"), ("Panama", "Panama City"), ("Costa Rica", "San Jose"),
    ("Jamaica", "Kingston"), ("Senegal", "Dakar"), ("Zambia", "Lusaka"),
]

for country, city in capitals:
    bare = country.removeprefix("the ")
    add(f"What is the capital of {country}?", f"The capital of {country} is {city}.")
    add(f"Which city is the capital of {country}?", f"{city} is the capital of {country}.")
    add(f"Tell me the capital city of {country}.", f"The capital city of {country} is {city}.")
    add(f"What is the capital city of {bare}?", f"The capital city of {bare} is {city}.")
    add(f"Which country has {city} as its capital?", f"{city} is the capital of {country}.")

# ------------------------------------------------------------
# ELEMENTS
# ------------------------------------------------------------

elements = [
    ("Hydrogen", "H", 1), ("Helium", "He", 2), ("Lithium", "Li", 3), ("Beryllium", "Be", 4),
    ("Boron", "B", 5), ("Carbon", "C", 6), ("Nitrogen", "N", 7), ("Oxygen", "O", 8),
    ("Fluorine", "F", 9), ("Neon", "Ne", 10), ("Sodium", "Na", 11), ("Magnesium", "Mg", 12),
    ("Aluminium", "Al", 13), ("Silicon", "Si", 14), ("Phosphorus", "P", 15), ("Sulfur", "S", 16),
    ("Chlorine", "Cl", 17), ("Argon", "Ar", 18), ("Potassium", "K", 19), ("Calcium", "Ca", 20),
    ("Iron", "Fe", 26), ("Copper", "Cu", 29), ("Zinc", "Zn", 30), ("Silver", "Ag", 47),
    ("Tin", "Sn", 50), ("Iodine", "I", 53), ("Gold", "Au", 79), ("Mercury", "Hg", 80),
    ("Lead", "Pb", 82), ("Uranium", "U", 92),
]

for name, symbol, number in elements:
    add(f"What is the symbol for {name.lower()}?", f"The chemical symbol for {name.lower()} is {symbol}.")
    add(f"What is the atomic number of {name.lower()}?", f"The atomic number of {name.lower()} is {number}.")
    add(f"Which element has the symbol {symbol}?", f"The symbol {symbol} stands for {name.lower()}.")
    add(f"Which element has atomic number {number}?", f"The element with atomic number {number} is {name.lower()}.")

# ------------------------------------------------------------
# PLANETS
# ------------------------------------------------------------

planets = ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"]
ordinals = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth"]

for i, p in enumerate(planets):
    add(f"Which is the {ordinals[i]} planet from the Sun?", f"The {ordinals[i]} planet from the Sun is {p}.")
    add(f"What is the position of {p} from the Sun?", f"{p} is the {ordinals[i]} planet from the Sun.")

add("How many planets are in the solar system?", "There are eight planets in the solar system: Mercury, Venus, Earth, Mars, Jupiter, Saturn, Uranus and Neptune.")
add("List the planets in order.", "In order from the Sun, the planets are Mercury, Venus, Earth, Mars, Jupiter, Saturn, Uranus and Neptune.")
add("Which planet is the largest?", "Jupiter is the largest planet in the solar system.")
add("Which planet is the smallest?", "Mercury is the smallest planet in the solar system.")
add("Which planet is called the red planet?", "Mars is called the red planet because of the iron oxide on its surface.")
add("Which planet has rings?", "Saturn is famous for its rings, although Jupiter, Uranus and Neptune also have faint rings.")
add("Which planet is the hottest?", "Venus is the hottest planet because its thick atmosphere traps heat.")
add("Which planet do we live on?", "We live on Earth, the third planet from the Sun.")
add("How many moons does Earth have?", "Earth has one natural moon.")

# ------------------------------------------------------------
# CALENDAR
# ------------------------------------------------------------

months = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
days_in = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
weekdays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

for i, m in enumerate(months):
    if m == "February":
        add("How many days are in February?", "February has 28 days, or 29 days in a leap year.")
        add("How many days does February have?", "February has 28 days, or 29 days in a leap year.")
    else:
        add(f"How many days are in {m}?", f"{m} has {days_in[i]} days.")
        add(f"How many days does {m} have?", f"{m} has {days_in[i]} days.")
    add(f"Which month comes after {m}?", f"{months[(i + 1) % 12]} comes after {m}.")
    add(f"Which month comes before {m}?", f"{months[(i - 1) % 12]} comes before {m}.")
    add(f"Which number month is {m}?", f"{m} is month number {i + 1} of the year.")

for i, d in enumerate(weekdays):
    add(f"Which day comes after {d}?", f"{weekdays[(i + 1) % 7]} comes after {d}.")
    add(f"Which day comes before {d}?", f"{weekdays[(i - 1) % 7]} comes before {d}.")

add("How many days are in a week?", "There are seven days in a week.")
add("List the days of the week.", "The days of the week are Monday, Tuesday, Wednesday, Thursday, Friday, Saturday and Sunday.")
add("How many months are in a year?", "There are twelve months in a year.")
add("List the months of the year.", "The months are January, February, March, April, May, June, July, August, September, October, November and December.")
add("How many days are in a year?", "A normal year has 365 days, and a leap year has 366 days.")
add("What is a leap year?", "A leap year has 366 days because February has an extra day. It happens about every four years.")
add("How many seasons are there?", "There are four seasons: spring, summer, autumn and winter.")
add("What are the four seasons?", "The four seasons are spring, summer, autumn and winter.")

# ------------------------------------------------------------
# MATHEMATICS (computed, so always correct)
# ------------------------------------------------------------

for _ in range(250):
    a, b = random.randint(1, 99), random.randint(1, 99)
    add(random.choice([f"What is {a} plus {b}?", f"What is {a} + {b}?", f"Calculate {a} plus {b}.", f"Add {a} and {b}."]),
        f"{a} plus {b} is {a + b}.")

for _ in range(200):
    a, b = random.randint(1, 99), random.randint(1, 99)
    a, b = max(a, b), min(a, b)
    add(random.choice([f"What is {a} minus {b}?", f"What is {a} - {b}?", f"Subtract {b} from {a}."]),
        f"{a} minus {b} is {a - b}.")

for a in range(2, 13):
    for b in range(2, 13):
        add(random.choice([f"What is {a} times {b}?", f"What is {a} x {b}?", f"What is {a} multiplied by {b}?"]),
            f"{a} times {b} is {a * b}.")

for _ in range(150):
    a, b = random.randint(2, 12), random.randint(2, 12)
    add(random.choice([f"What is {a * b} divided by {a}?", f"What is {a * b} / {a}?", f"Divide {a * b} by {a}."]),
        f"{a * b} divided by {a} is {b}.")

for n in range(1, 21):
    add(f"What is {n} squared?", f"{n} squared is {n * n}.")
    add(f"What is the square of {n}?", f"The square of {n} is {n * n}.")
    add(f"What is the square root of {n * n}?", f"The square root of {n * n} is {n}.")

for n in range(1, 11):
    add(f"What is {n} cubed?", f"{n} cubed is {n ** 3}.")

for p in (10, 20, 25, 50, 75):
    for base in (40, 80, 100, 120, 200, 400, 500, 1000):
        add(f"What is {p} percent of {base}?", f"{p} percent of {base} is {base * p // 100}.")

for n in range(1, 61):
    kind = "even" if n % 2 == 0 else "odd"
    add(f"Is {n} even or odd?", f"{n} is {kind}.")

for n in range(2, 50):
    prime = all(n % d for d in range(2, int(n ** 0.5) + 1))
    add(f"Is {n} a prime number?", f"Yes, {n} is a prime number." if prime else f"No, {n} is not a prime number.")

add("What are the first ten prime numbers?", "The first ten prime numbers are 2, 3, 5, 7, 11, 13, 17, 19, 23 and 29.")
add("What is pi?", "Pi is the ratio of a circle's circumference to its diameter. It is approximately 3.14159.")
add("What is the value of pi?", "The value of pi is approximately 3.14159.")
add("How many sides does a triangle have?", "A triangle has three sides.")
add("How many sides does a square have?", "A square has four equal sides.")
add("How many sides does a hexagon have?", "A hexagon has six sides.")
add("How many sides does an octagon have?", "An octagon has eight sides.")
add("How many degrees are in a circle?", "A full circle has 360 degrees.")
add("How many degrees are in a triangle?", "The three angles of a triangle add up to 180 degrees.")
add("What is the area of a rectangle?", "The area of a rectangle is its length multiplied by its width.")
add("What is the area of a circle?", "The area of a circle is pi multiplied by the radius squared.")
add("What is the perimeter of a square?", "The perimeter of a square is four times the length of one side.")
add("What is the Pythagorean theorem?", "In a right triangle, the square of the longest side equals the sum of the squares of the other two sides.")
add("What is zero?", "Zero is the number that represents nothing or no quantity. It is neither positive nor negative.")
add("What is a million?", "A million is 1,000,000, which is one thousand thousands.")
add("What is a billion?", "A billion is 1,000,000,000, which is one thousand millions.")

# ------------------------------------------------------------
# UNITS
# ------------------------------------------------------------

facts = [
    ("How many seconds are in a minute?", "There are 60 seconds in a minute."),
    ("How many minutes are in an hour?", "There are 60 minutes in an hour."),
    ("How many hours are in a day?", "There are 24 hours in a day."),
    ("How many weeks are in a year?", "There are 52 weeks in a year."),
    ("How many meters are in a kilometer?", "There are 1000 meters in a kilometer."),
    ("How many centimeters are in a meter?", "There are 100 centimeters in a meter."),
    ("How many millimeters are in a centimeter?", "There are 10 millimeters in a centimeter."),
    ("How many grams are in a kilogram?", "There are 1000 grams in a kilogram."),
    ("How many milliliters are in a liter?", "There are 1000 milliliters in a liter."),
    ("How many inches are in a foot?", "There are 12 inches in a foot."),
    ("How many feet are in a yard?", "There are 3 feet in a yard."),
    ("How many feet are in a mile?", "There are 5280 feet in a mile."),
    ("How many ounces are in a pound?", "There are 16 ounces in a pound."),
    ("How many centimeters are in an inch?", "One inch is 2.54 centimeters."),
    ("How many kilometers are in a mile?", "One mile is about 1.609 kilometers."),
    ("How many pounds are in a kilogram?", "One kilogram is about 2.2 pounds."),
    ("What is the freezing point of water in Celsius?", "Water freezes at 0 degrees Celsius."),
    ("What is the boiling point of water in Celsius?", "Water boils at 100 degrees Celsius at sea level."),
    ("What is the freezing point of water in Fahrenheit?", "Water freezes at 32 degrees Fahrenheit."),
    ("What is the boiling point of water in Fahrenheit?", "Water boils at 212 degrees Fahrenheit at sea level."),
    ("How do I convert Celsius to Fahrenheit?", "Multiply the Celsius value by 9, divide by 5, and add 32."),
    ("How do I convert Fahrenheit to Celsius?", "Subtract 32 from the Fahrenheit value, multiply by 5, and divide by 9."),
]
for q, a in facts:
    add(q, a)

for h in range(2, 13):
    add(f"How many minutes are in {h} hours?", f"There are {h * 60} minutes in {h} hours.")
for d in range(2, 15):
    add(f"How many hours are in {d} days?", f"There are {d * 24} hours in {d} days.")
for k in range(2, 11):
    add(f"How many meters are in {k} kilometers?", f"There are {k * 1000} meters in {k} kilometers.")
for k in range(2, 11):
    add(f"How many grams are in {k} kilograms?", f"There are {k * 1000} grams in {k} kilograms.")
for w in range(2, 11):
    add(f"How many days are in {w} weeks?", f"There are {w * 7} days in {w} weeks.")
for c in (0, 10, 20, 25, 30, 37, 40, 100):
    f = c * 9 // 5 + 32 if (c * 9) % 5 == 0 else None
    if f is not None:
        add(f"What is {c} degrees Celsius in Fahrenheit?", f"{c} degrees Celsius is {f} degrees Fahrenheit.")

# ------------------------------------------------------------
# OPPOSITES
# ------------------------------------------------------------

opposites = [
    ("hot", "cold"), ("big", "small"), ("fast", "slow"), ("happy", "sad"), ("up", "down"),
    ("day", "night"), ("old", "new"), ("hard", "soft"), ("light", "dark"), ("open", "close"),
    ("full", "empty"), ("early", "late"), ("rich", "poor"), ("strong", "weak"), ("long", "short"),
    ("high", "low"), ("near", "far"), ("clean", "dirty"), ("true", "false"), ("begin", "end"),
    ("easy", "difficult"), ("young", "old"), ("wet", "dry"), ("loud", "quiet"), ("good", "bad"),
    ("love", "hate"), ("win", "lose"), ("push", "pull"), ("buy", "sell"), ("ask", "answer"),
    ("inside", "outside"), ("above", "below"), ("left", "right"), ("always", "never"), ("sweet", "sour"),
]
for a, b in opposites:
    add(f"What is the opposite of {a}?", f"The opposite of {a} is {b}.")
    add(f"What is the opposite of {b}?", f"The opposite of {b} is {a}.")
    add(f"Tell me an antonym of {a}.", f"An antonym of {a} is {b}.")

# ------------------------------------------------------------
# DEFINITIONS
# ------------------------------------------------------------

definitions = {
    # computing and programming
    "a variable": "A variable is a named location in memory that stores a value which can change.",
    "a function": "A function is a reusable block of code that performs a specific task.",
    "a loop": "A loop repeats a block of code while a condition is true or for a set number of times.",
    "an algorithm": "An algorithm is a step by step procedure for solving a problem.",
    "an array": "An array is an ordered collection of items stored one after another and accessed by position.",
    "a list": "A list is an ordered collection of items. In Python, lists can be changed after they are created.",
    "a string": "A string is a sequence of characters, such as a word or a sentence.",
    "an integer": "An integer is a whole number with no fractional part, such as -3, 0 or 42.",
    "a float": "A float is a number with a decimal point, such as 3.14.",
    "a boolean": "A boolean is a value that is either true or false.",
    "a class": "A class is a blueprint used to create objects that share data and behavior.",
    "an object": "An object is an instance of a class that holds data and can perform actions.",
    "a method": "A method is a function that belongs to a class or an object.",
    "a parameter": "A parameter is a variable listed in a function definition that receives a value when the function is called.",
    "recursion": "Recursion is a technique where a function calls itself to solve smaller versions of a problem.",
    "a compiler": "A compiler is a program that translates source code into machine code before the program runs.",
    "an interpreter": "An interpreter is a program that reads and runs source code line by line.",
    "a bug": "A bug is a mistake in a program that makes it behave in an unexpected way.",
    "debugging": "Debugging is the process of finding and fixing bugs in a program.",
    "syntax": "Syntax is the set of rules that defines how code must be written in a programming language.",
    "a library": "A library is a collection of ready made code that programmers can reuse.",
    "a framework": "A framework is a set of tools and rules that provides a structure for building software.",
    "an API": "An API is a set of rules that allows one piece of software to talk to another.",
    "a database": "A database is an organized collection of data that can be stored, searched and updated.",
    "SQL": "SQL is a language used to store, search and manage data in relational databases.",
    "a server": "A server is a computer or program that provides data or services to other computers.",
    "a client": "A client is a device or program that requests services or data from a server.",
    "a web browser": "A web browser is a program used to open and view websites, such as Chrome or Firefox.",
    "HTML": "HTML is the markup language used to structure the content of web pages.",
    "CSS": "CSS is the language used to control the style and layout of web pages.",
    "JavaScript": "JavaScript is a programming language mostly used to make web pages interactive.",
    "Python": "Python is a popular programming language known for its simple, readable syntax.",
    "C++": "C++ is a fast, general purpose programming language used for games, systems and performance critical software.",
    "Java": "Java is a widely used programming language that runs on many kinds of devices.",
    "an operating system": "An operating system is the main software that manages a computer's hardware and runs other programs, such as Windows, Linux or macOS.",
    "a CPU": "A CPU is the central processing unit, the part of a computer that carries out instructions.",
    "RAM": "RAM is the short term memory of a computer. It holds the data that programs are using right now.",
    "a hard drive": "A hard drive is a device that stores data permanently, even when the computer is turned off.",
    "a GPU": "A GPU is a processor designed to handle many calculations at once, often used for graphics and machine learning.",
    "software": "Software is a set of instructions that tells a computer what to do.",
    "hardware": "Hardware is the physical parts of a computer, such as the keyboard, screen and processor.",
    "binary": "Binary is a number system that uses only two digits, 0 and 1, and it is how computers store information.",
    "a bit": "A bit is the smallest unit of data in a computer. It is either 0 or 1.",
    "a byte": "A byte is a unit of data made of eight bits.",
    "a file": "A file is a named collection of data stored on a device.",
    "the internet": "The internet is a global network that connects computers and other devices around the world.",
    "a website": "A website is a collection of web pages that can be visited using an address on the internet.",
    "a URL": "A URL is the address of a web page or resource on the internet.",
    "an IP address": "An IP address is a number that identifies a device on a network.",
    "encryption": "Encryption is the process of scrambling data so that only authorized people can read it.",
    "a password": "A password is a secret word or phrase used to prove your identity and protect an account.",
    "a firewall": "A firewall is a security system that controls which network traffic is allowed in or out.",
    "malware": "Malware is harmful software designed to damage a computer or steal information.",
    "cloud computing": "Cloud computing means using servers on the internet to store data and run programs instead of using only your own computer.",
    "Git": "Git is a version control system that tracks changes to files and helps people work together on code.",
    "open source software": "Open source software is software whose source code is available for anyone to read, use and improve.",
    "artificial intelligence": "Artificial intelligence is the field of computer science that builds systems able to perform tasks that normally need human intelligence.",
    "machine learning": "Machine learning is a method where computers learn patterns from data instead of being given fixed rules.",
    "a neural network": "A neural network is a computer model made of connected layers of simple units that learns patterns from data.",
    "a dataset": "A dataset is a collection of data used for analysis or for training a model.",
    "a token": "In language models, a token is a small piece of text, such as a word or part of a word, that the model reads and writes.",
    "a transformer": "A transformer is a neural network design that uses attention to process sequences such as text.",
    "overfitting": "Overfitting happens when a model memorizes its training data and performs poorly on new data.",
    "a language model": "A language model is a program that predicts the next word or token in a text.",
    "training": "In machine learning, training is the process of adjusting a model so that it makes better predictions from data.",
    # science
    "an atom": "An atom is the smallest unit of an element. It has a nucleus of protons and neutrons surrounded by electrons.",
    "a molecule": "A molecule is a group of two or more atoms bonded together.",
    "a cell": "A cell is the basic building block of all living things.",
    "DNA": "DNA is the molecule that carries the genetic instructions of living things.",
    "gravity": "Gravity is the force that pulls objects toward each other, and it keeps us on the ground.",
    "energy": "Energy is the ability to do work or cause change.",
    "a force": "A force is a push or a pull that can change how an object moves.",
    "photosynthesis": "Photosynthesis is the process plants use to turn sunlight, water and carbon dioxide into food and oxygen.",
    "evolution": "Evolution is the gradual change of living things over many generations.",
    "an ecosystem": "An ecosystem is a community of living things and their environment interacting together.",
    "climate": "Climate is the average weather of a place over a long period of time.",
    "weather": "Weather is the condition of the atmosphere at a certain time and place, such as rain, wind or sunshine.",
    "a volcano": "A volcano is an opening in the Earth's surface through which molten rock, ash and gas can erupt.",
    "an earthquake": "An earthquake is a shaking of the ground caused by a sudden movement of rock in the Earth's crust.",
    "electricity": "Electricity is a form of energy caused by the movement of electric charge.",
    "a magnet": "A magnet is an object that attracts iron and creates a magnetic field.",
    "light": "Light is a form of energy that lets us see. It travels very fast, at about 300,000 kilometers per second.",
    "sound": "Sound is a vibration that travels through air or other materials and can be heard.",
    "temperature": "Temperature is a measure of how hot or cold something is.",
    "mass": "Mass is the amount of matter in an object.",
    "density": "Density is how much mass an object has in a given volume.",
    "an element": "An element is a pure substance made of only one kind of atom, such as oxygen or gold.",
    "a compound": "A compound is a substance made of two or more elements chemically joined together.",
    "an acid": "An acid is a substance that tastes sour and has a pH lower than 7.",
    "a galaxy": "A galaxy is a huge group of stars, gas and dust held together by gravity.",
    "a star": "A star is a huge ball of hot gas that produces light and heat, like the Sun.",
    "a planet": "A planet is a large object that orbits a star and does not produce its own light.",
    "the Moon": "The Moon is Earth's natural satellite and it orbits the Earth about once every 27 days.",
    "an orbit": "An orbit is the curved path an object takes around another object because of gravity.",
    "a black hole": "A black hole is a region of space where gravity is so strong that nothing, not even light, can escape.",
    "the atmosphere": "The atmosphere is the layer of gases that surrounds the Earth.",
    "the water cycle": "The water cycle is the continuous movement of water through evaporation, condensation and precipitation.",
    "a fossil": "A fossil is the preserved remains or traces of a plant or animal that lived long ago.",
    "a vaccine": "A vaccine is a medicine that trains the body to fight a particular disease.",
    "bacteria": "Bacteria are tiny single celled organisms. Some are helpful and some cause disease.",
    "a virus": "A virus is a tiny infectious agent that can only multiply inside the cells of a living thing.",
    "the immune system": "The immune system is the body's defense system against germs and disease.",
    "a protein": "A protein is a large molecule that builds and repairs body tissues and performs many tasks in cells.",
    "an organism": "An organism is any living thing, such as a plant, an animal or a bacterium.",
    "science": "Science is the systematic study of the natural world through observation and experiments.",
    # mathematics
    "a fraction": "A fraction represents a part of a whole, written as one number over another, such as 1/2.",
    "a decimal": "A decimal is a number that uses a decimal point to show parts smaller than one.",
    "a percentage": "A percentage is a number expressed as a part of 100.",
    "a prime number": "A prime number is a number greater than 1 that can only be divided evenly by 1 and itself.",
    "an equation": "An equation is a statement that two expressions are equal.",
    "a triangle": "A triangle is a shape with three sides and three angles.",
    "a circle": "A circle is a round shape where every point on the edge is the same distance from the center.",
    "an angle": "An angle is the amount of turn between two lines that meet at a point.",
    "the average": "The average is found by adding up all the values and dividing by how many there are.",
    "the median": "The median is the middle value when numbers are arranged in order.",
    "probability": "Probability is a measure of how likely it is that something will happen.",
    "geometry": "Geometry is the branch of mathematics that studies shapes, sizes and space.",
    "algebra": "Algebra is the branch of mathematics that uses letters and symbols to represent numbers in equations.",
    "calculus": "Calculus is the branch of mathematics that studies change and accumulation.",
    "statistics": "Statistics is the science of collecting, analyzing and interpreting data.",
    "mathematics": "Mathematics is the study of numbers, patterns, quantities, shapes and relationships.",
    "a number": "A number is a mathematical object used to count, measure and label.",
    # general
    "democracy": "Democracy is a system of government in which people choose their leaders by voting.",
    "the economy": "The economy is the system of making, buying, selling and using goods and services.",
    "inflation": "Inflation is a general rise in prices over time, which reduces what money can buy.",
    "money": "Money is something people use to buy goods and services.",
    "a bank": "A bank is an institution that keeps money safe, gives loans and offers financial services.",
    "a tax": "A tax is money that people and businesses pay to the government.",
    "a government": "A government is the group of people and institutions that makes laws and runs a country.",
    "culture": "Culture is the shared customs, beliefs, art and way of life of a group of people.",
    "language": "Language is a system of words and rules that people use to communicate.",
    "history": "History is the study of past events and how they shaped the world.",
    "geography": "Geography is the study of the Earth, its places, climates and people.",
    "a continent": "A continent is one of the seven large landmasses on Earth.",
    "population": "Population is the number of people living in a place.",
    "a library": "A library is a place that keeps books and other materials for people to read or borrow.",
    "exercise": "Exercise is physical activity that keeps the body fit and healthy.",
    "nutrition": "Nutrition is how food provides the substances the body needs to grow and stay healthy.",
    "a vitamin": "A vitamin is a nutrient the body needs in small amounts to stay healthy.",
    "a novel": "A novel is a long fictional story written in prose.",
    "a poem": "A poem is a piece of writing that uses rhythm, imagery and carefully chosen words to express ideas or feelings.",
    "friendship": "Friendship is a close and caring relationship between people who trust and support each other.",
    "a habit": "A habit is something you do regularly, often without thinking about it.",
}

for key, definition in definitions.items():
    bare = key
    for article in ("a ", "an ", "the "):
        if bare.startswith(article):
            bare = bare[len(article):]
            break
    add(f"What is {key}?", definition)
    add(f"Can you explain {key}?", definition)
    add(f"Define {bare}.", definition)
    add(f"Tell me about {key}.", definition)
    add(f"What does {bare} mean?", definition)

# ------------------------------------------------------------
# GENERAL KNOWLEDGE
# ------------------------------------------------------------

general = [
    ("How many continents are there?", "There are seven continents: Africa, Antarctica, Asia, Australia, Europe, North America and South America."),
    ("List the continents.", "The continents are Africa, Antarctica, Asia, Australia, Europe, North America and South America."),
    ("Which is the largest continent?", "Asia is the largest continent by both area and population."),
    ("Which is the smallest continent?", "Australia is the smallest continent."),
    ("How many oceans are there?", "There are five oceans: the Pacific, Atlantic, Indian, Southern and Arctic."),
    ("Which is the largest ocean?", "The Pacific Ocean is the largest ocean."),
    ("Which is the longest river in the world?", "The Nile is traditionally listed as the longest river, at about 6,650 kilometers, although some measurements place the Amazon first."),
    ("Which is the tallest mountain in the world?", "Mount Everest is the tallest mountain above sea level, at about 8,849 meters."),
    ("Which is the largest country in the world by area?", "Russia is the largest country in the world by area."),
    ("Which is the most populous country?", "India is currently the most populous country, with China close behind."),
    ("Which is the largest desert in the world?", "Antarctica is the largest desert overall, and the Sahara is the largest hot desert."),
    ("Which is the largest mammal?", "The blue whale is the largest mammal and the largest animal known to have lived."),
    ("Which is the fastest land animal?", "The cheetah is the fastest land animal."),
    ("Which is the tallest animal?", "The giraffe is the tallest animal."),
    ("Which is the largest bird?", "The ostrich is the largest living bird."),
    ("Which is the hardest natural substance?", "Diamond is the hardest natural substance."),
    ("Which is the largest organ of the human body?", "The skin is the largest organ of the human body."),
    ("How many bones are in the human body?", "An adult human has 206 bones."),
    ("How many chambers does the human heart have?", "The human heart has four chambers."),
    ("What is the normal human body temperature?", "Normal body temperature is about 37 degrees Celsius, or 98.6 degrees Fahrenheit."),
    ("What is the chemical formula of water?", "The chemical formula of water is H2O."),
    ("What is the chemical formula of table salt?", "Table salt is sodium chloride, with the formula NaCl."),
    ("What is the chemical formula of carbon dioxide?", "The chemical formula of carbon dioxide is CO2."),
    ("Which gas do plants absorb?", "Plants absorb carbon dioxide and release oxygen."),
    ("Which gas do humans breathe out?", "Humans breathe out carbon dioxide."),
    ("Which gas makes up most of the air?", "Nitrogen makes up about 78 percent of the air, and oxygen makes up about 21 percent."),
    ("How fast does light travel?", "Light travels at about 299,792 kilometers per second."),
    ("What is the closest star to Earth?", "The Sun is the closest star to Earth. The closest star after the Sun is Proxima Centauri."),
    ("How long does Earth take to go around the Sun?", "Earth takes about 365 days to orbit the Sun."),
    ("Why is the sky blue?", "The sky looks blue because air scatters blue light from the Sun more than other colors."),
    ("Why do we have seasons?", "We have seasons because the Earth is tilted on its axis as it orbits the Sun."),
    ("What causes day and night?", "Day and night happen because the Earth rotates once about every 24 hours."),
    ("What causes tides?", "Tides are caused mainly by the gravitational pull of the Moon and the Sun on the oceans."),
    ("What causes rain?", "Rain forms when water vapor in the air cools into droplets that become heavy enough to fall."),
    ("What are the colors of the rainbow?", "The colors of the rainbow are red, orange, yellow, green, blue, indigo and violet."),
    ("What are the primary colors?", "In traditional art, the primary colors are red, yellow and blue."),
    ("Who wrote Romeo and Juliet?", "Romeo and Juliet was written by William Shakespeare."),
    ("Who painted the Mona Lisa?", "The Mona Lisa was painted by Leonardo da Vinci."),
    ("Who developed the theory of relativity?", "Albert Einstein developed the theory of relativity."),
    ("Who described the law of gravity?", "Isaac Newton described the law of universal gravitation."),
    ("Who invented the telephone?", "Alexander Graham Bell is traditionally credited with inventing the telephone."),
    ("Who invented the light bulb?", "Thomas Edison developed the first practical light bulb, building on the work of others."),
    ("Who was the first person to walk on the Moon?", "Neil Armstrong was the first person to walk on the Moon, in 1969."),
    ("Who was the first president of the United States?", "George Washington was the first president of the United States."),
    ("Who is known as the Father of the Nation in India?", "Mahatma Gandhi is known as the Father of the Nation in India."),
    ("Who wrote the Indian national anthem?", "The Indian national anthem, Jana Gana Mana, was written by Rabindranath Tagore."),
    ("When did India become independent?", "India became independent on 15 August 1947."),
    ("When is Indian Republic Day?", "Republic Day in India is celebrated on 26 January."),
    ("What is the national animal of India?", "The national animal of India is the Bengal tiger."),
    ("What is the national bird of India?", "The national bird of India is the Indian peafowl."),
    ("What is the currency of India?", "The currency of India is the Indian rupee."),
    ("How many states are in India?", "India has 28 states and 8 union territories."),
    ("Where is the Taj Mahal?", "The Taj Mahal is in Agra, India. It was built by the emperor Shah Jahan."),
    ("Where is the Great Wall located?", "The Great Wall is located in China."),
    ("Where are the pyramids of Giza?", "The pyramids of Giza are in Egypt, near Cairo."),
    ("Where is the Eiffel Tower?", "The Eiffel Tower is in Paris, France."),
    ("What is the currency of Japan?", "The currency of Japan is the yen."),
    ("What is the currency of the United States?", "The currency of the United States is the dollar."),
    ("What is the currency of the United Kingdom?", "The currency of the United Kingdom is the pound sterling."),
    ("What is the currency used in Europe?", "Many European countries use the euro."),
    ("How many states are in the United States?", "The United States has 50 states."),
    ("Who created Python?", "Python was created by Guido van Rossum and first released in 1991."),
    ("Who created C++?", "C++ was created by Bjarne Stroustrup."),
    ("Who created Linux?", "Linux was created by Linus Torvalds."),
    ("Who invented the World Wide Web?", "The World Wide Web was invented by Tim Berners-Lee."),
    ("What does CPU stand for?", "CPU stands for central processing unit."),
    ("What does RAM stand for?", "RAM stands for random access memory."),
    ("What does HTML stand for?", "HTML stands for HyperText Markup Language."),
    ("What does USB stand for?", "USB stands for Universal Serial Bus."),
    ("What does AI stand for?", "AI stands for artificial intelligence."),
    ("What does GPS stand for?", "GPS stands for Global Positioning System."),
    ("What does NASA stand for?", "NASA stands for the National Aeronautics and Space Administration."),
    ("How many players are in a football team?", "A football (soccer) team has 11 players on the field."),
    ("How many players are in a cricket team?", "A cricket team has 11 players on the field."),
    ("How often are the Olympic Games held?", "The Summer Olympic Games are held every four years."),
    ("What is the most spoken language in the world?", "English is the most widely spoken language overall, and Mandarin Chinese has the most native speakers."),
    ("How many letters are in the English alphabet?", "The English alphabet has 26 letters."),
    ("What are the vowels?", "The vowels in English are a, e, i, o and u."),
    ("How many senses do humans have?", "Humans are usually said to have five senses: sight, hearing, smell, taste and touch."),
    ("How many legs does a spider have?", "A spider has eight legs."),
    ("How many legs does an insect have?", "An insect has six legs."),
    ("What do bees make?", "Bees make honey and beeswax."),
    ("What do cows give us?", "Cows give us milk."),
    ("What is a baby dog called?", "A baby dog is called a puppy."),
    ("What is a baby cat called?", "A baby cat is called a kitten."),
    ("What is a baby cow called?", "A baby cow is called a calf."),
    ("What is a group of lions called?", "A group of lions is called a pride."),
    ("Is a tomato a fruit or a vegetable?", "Botanically, a tomato is a fruit, although it is usually cooked and eaten like a vegetable."),
    ("Is the Sun a star or a planet?", "The Sun is a star."),
    ("Is the Earth flat?", "No. The Earth is a sphere, slightly flattened at the poles."),
    ("Is a whale a fish?", "No. A whale is a mammal, not a fish."),
    ("Is a bat a bird?", "No. A bat is a mammal. It is the only mammal that can truly fly."),
    ("What do plants need to grow?", "Plants need sunlight, water, air and nutrients from the soil to grow."),
    ("What is the Sun made of?", "The Sun is made mostly of hydrogen and helium."),
    ("What is the Moon made of?", "The Moon is made mostly of rock."),
    ("How old is the Earth?", "The Earth is about 4.5 billion years old."),
    ("How far is the Moon from Earth?", "The Moon is about 384,000 kilometers from Earth."),
    ("Which metal is liquid at room temperature?", "Mercury is the metal that is liquid at room temperature."),
    ("What is the largest planet?", "Jupiter is the largest planet in the solar system."),
    ("What is the smallest country in the world?", "Vatican City is the smallest country in the world."),
]
for q, a in general:
    add(q, a)

# ------------------------------------------------------------
# CODING
# ------------------------------------------------------------

coding = [
    ("How do I print text in Python?", "Use the print function, for example: print(\"Hello, world!\")"),
    ("How do I write a comment in Python?", "Start the line with a hash symbol, for example: # this is a comment"),
    ("How do I create a list in Python?", "Use square brackets, for example: numbers = [1, 2, 3]"),
    ("How do I add an item to a list in Python?", "Use the append method, for example: numbers.append(4)"),
    ("How do I get the length of a list in Python?", "Use the len function, for example: len(numbers)"),
    ("How do I write a for loop in Python?", "Use for and range, for example: for i in range(5): print(i)"),
    ("How do I write a while loop in Python?", "Use while with a condition, for example: while x < 10: x += 1"),
    ("How do I write an if statement in Python?", "Use if, elif and else, for example: if x > 5: print(\"big\") else: print(\"small\")"),
    ("How do I define a function in Python?", "Use the def keyword, for example: def add(a, b): return a + b"),
    ("How do I create a dictionary in Python?", "Use curly braces with keys and values, for example: person = {\"name\": \"Sam\", \"age\": 20}"),
    ("How do I read a file in Python?", "Use open inside a with block, for example: with open(\"data.txt\") as f: text = f.read()"),
    ("How do I write to a file in Python?", "Open the file in write mode, for example: with open(\"out.txt\", \"w\") as f: f.write(\"hello\")"),
    ("How do I import a module in Python?", "Use the import keyword, for example: import math"),
    ("How do I get user input in Python?", "Use the input function, for example: name = input(\"Your name: \")"),
    ("How do I convert a string to an integer in Python?", "Use the int function, for example: number = int(\"42\")"),
    ("How do I create a class in Python?", "Use the class keyword, for example: class Dog: def __init__(self, name): self.name = name"),
    ("How do I handle errors in Python?", "Use try and except, for example: try: x = 1 / 0 except ZeroDivisionError: print(\"error\")"),
    ("How do I install a package in Python?", "Use pip in the terminal, for example: pip install requests"),
    ("How do I sort a list in Python?", "Use the sorted function or the sort method, for example: numbers.sort()"),
    ("How do I print text in C++?", "Use cout from iostream, for example: std::cout << \"Hello, world!\" << std::endl;"),
    ("How do I write Hello World in C++?", "Include iostream and print in main: #include <iostream> int main() { std::cout << \"Hello, world!\"; return 0; }"),
    ("How do I declare a variable in C++?", "Write the type and the name, for example: int age = 20;"),
    ("How do I write a for loop in C++?", "Use for with three parts, for example: for (int i = 0; i < 5; i++) { std::cout << i; }"),
    ("How do I print text in JavaScript?", "Use console.log, for example: console.log(\"Hello, world!\");"),
    ("How do I declare a variable in JavaScript?", "Use let or const, for example: let count = 0; const name = \"Sam\";"),
    ("How do I write a function in JavaScript?", "Use the function keyword, for example: function add(a, b) { return a + b; }"),
    ("How do I make a heading in HTML?", "Use the h1 tag, for example: <h1>My heading</h1>"),
    ("How do I make a link in HTML?", "Use the a tag with href, for example: <a href=\"https://example.com\">Click here</a>"),
    ("How do I add an image in HTML?", "Use the img tag, for example: <img src=\"photo.jpg\" alt=\"A photo\">"),
    ("How do I change text color in CSS?", "Use the color property, for example: p { color: blue; }"),
    ("How do I select all rows in SQL?", "Use SELECT with an asterisk, for example: SELECT * FROM users;"),
    ("How do I insert data in SQL?", "Use INSERT INTO, for example: INSERT INTO users (name) VALUES ('Sam');"),
    ("What is the difference between a list and a tuple in Python?", "A list can be changed after it is created, but a tuple cannot be changed."),
    ("What is the difference between a compiler and an interpreter?", "A compiler translates the whole program before it runs, while an interpreter runs the code line by line."),
    ("What is the difference between RAM and storage?", "RAM is fast, temporary memory used while programs run, and storage keeps data permanently."),
    ("What is the difference between a function and a method?", "A function stands alone, while a method belongs to a class or an object."),
    ("Which programming language should I learn first?", "Python is a good first language because its syntax is simple and it is used in many fields."),
    ("How do I become a good programmer?", "Practice every day, build small projects, read other people's code, and learn to debug carefully."),
    ("How can I learn programming?", "Pick one language such as Python, follow a beginner course, and build small projects to practice what you learn."),
    ("How do I fix a bug?", "Read the error message, find the line that causes it, test small parts of the code, and fix one thing at a time."),
]
for q, a in coding:
    add(q, a)

# ------------------------------------------------------------
# EVERYDAY ADVICE
# ------------------------------------------------------------

advice = [
    ("How can I study better?", "Study in short focused sessions, remove distractions, practice with questions, and review the material regularly."),
    ("How can I focus better?", "Turn off notifications, work in short blocks of 25 to 50 minutes, and take short breaks between them."),
    ("How can I sleep better?", "Keep a regular sleep time, avoid screens before bed, and keep your room dark and quiet."),
    ("How many hours of sleep do I need?", "Most adults need about 7 to 9 hours of sleep each night."),
    ("How much water should I drink?", "Many adults need around two liters of fluids a day, but it depends on your body, the weather and your activity."),
    ("How can I stay healthy?", "Eat a balanced diet, exercise regularly, sleep enough, drink water, and see a doctor when you feel unwell."),
    ("How can I manage my time?", "Make a daily list, do the most important task first, and avoid doing many things at once."),
    ("How can I improve my English?", "Read every day, listen to English audio, practice speaking, and write short texts regularly."),
    ("How can I save money?", "Track your spending, make a budget, avoid unnecessary purchases and set aside a part of your income each month."),
    ("How can I be more productive?", "Plan your day, work on one task at a time, take breaks and avoid distractions."),
    ("How can I make friends?", "Be friendly, show interest in other people, join groups with shared interests and be a good listener."),
    ("How can I reduce stress?", "Exercise, sleep well, take breaks, talk to someone you trust and spend time on things you enjoy."),
    ("How can I learn faster?", "Practice what you learn, teach it to someone else, and review it a little each day."),
    ("How can I remember things better?", "Review them at spaced intervals, link them to things you already know and test yourself."),
    ("How do I write a good essay?", "Plan your main points, write a clear introduction, support each point with evidence and finish with a short conclusion."),
    ("How do I prepare for an exam?", "Make a study plan, practice past questions, review your weak topics and get enough sleep before the exam."),
    ("How do I start a business?", "Find a problem people care about, test your idea on a small scale, plan your costs and learn from your first customers."),
    ("What is a healthy breakfast?", "A healthy breakfast can include fruit, whole grains, eggs or yogurt, and a source of protein."),
    ("Why is exercise important?", "Exercise strengthens the heart and muscles, improves mood and helps you sleep better."),
    ("Why is reading important?", "Reading builds vocabulary, improves focus and helps you learn about new ideas and people."),
    ("Why is sleep important?", "Sleep lets the body repair itself and helps the brain store memories and stay focused."),
    ("Why do we need to drink water?", "Water helps the body control temperature, move nutrients and remove waste."),
    ("Why do we need to eat?", "Food gives the body energy and the materials it needs to grow and repair itself."),
    ("Why is it important to go to school?", "School teaches knowledge and skills, and it helps you build friendships and prepare for the future."),
]
for q, a in advice:
    add(q, a)

# ------------------------------------------------------------
# WRITE FILE
# ------------------------------------------------------------

seen = set()
unique = []
for q, a in pairs:
    key = q.casefold()
    if key in seen:
        continue
    seen.add(key)
    unique.append((q, a))

print(f"Unique question and answer pairs: {len(unique)}")

os.makedirs(OUT_DIR, exist_ok=True)

blocks = []
for _ in range(REPEAT):
    shuffled = unique[:]
    random.shuffle(shuffled)
    for q, a in shuffled:
        blocks.append(f"<|user|>{q}<|end|><|assistant|>{a}<|end|>")

with open(OUT_FILE, "w", encoding="utf-8") as f:
    f.write("\n\n".join(blocks))

print(f"Wrote {len(blocks)} examples to {OUT_FILE}")