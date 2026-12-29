"""Questions with one certain answer: what is said, and above all what is left to the brain. No window, no model.

    python lab/sums_test.py
"""
import datetime as dt, os, re, sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
LAB = Path(__file__).resolve().parent
sys.path[:0] = [str(LAB.parent / "src"), str(LAB)]; sys.stdout.reconfigure(encoding="utf-8")
import host as hosts, pilot, reflex, sums, tongue
good = bad = 0
NOW = dt.datetime(2026, 12, 25, 15, 0)          # a Friday, three in the afternoon


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    if not ok: print("FAIL", name, f"| {seen!r}"[:300], flush=True)


SUMS = {
    "what is 8-negative 3": "8 minus minus 3 is 11.", "what is 8\u2212negative 3": "8 minus minus 3 is 11.",
    "what is 8-negative3": "8 minus minus 3 is 11.", "what is eight\u2212negative three": "8 minus minus 3 is 11.",
    "what is twenty-one-negative three": "21 minus minus 3 is 24.",
    "what's 17 times 23": "17 times 23 is 391.", "What is seventeen times twenty-three?": "17 times 23 is 391.", "17 * 23": "17 times 23 is 391.", "17 x 23 =": "17 times 23 is 391.", "17 \u00d7 23 = ?": "17 times 23 is 391.",
    "Hey Terp, can you tell me what 17 times 23 is, please?": "17 times 23 is 391.", "calculate 24/7": "24 divided by 7 is about 3.43.", "what is 240 divided by 7": "240 divided by 7 is about 34.29.", "What's 240 divided by 8?": "240 divided by 8 is 30.",
    "how much is 1,250 plus 375": "1,250 plus 375 is 1,625.", "what's 0.1 plus 0.2": "0.1 plus 0.2 is 0.3.", "what's 5 minus 8": "5 minus 8 is minus 3.", "what's three point five times two": "3.5 times 2 is 7.",
    "what's a hundred and five times 3": "105 times 3 is 315.", "what's two thousand three hundred and forty five plus 5": "2,345 plus 5 is 2,350.", "what's 2.5 million divided by 4": "2,500,000 divided by 4 is 625,000.",
    "what's two and a half times four": "2.5 times 4 is 10.", "what's 3 dozen plus 4": "36 plus 4 is 40.", "what's minus 5 times 3": "Minus 5 times 3 is minus 15.", "what's 5 times minus 3": "5 times minus 3 is minus 15.",
    "what's 1 divided by 3": "1 divided by 3 is about 0.333.", "what's 1 divided by 8": "1 divided by 8 is 0.125.", "what's 1 divided by 700": "1 divided by 700 is about 0.00143.", "0.00001 times 3": "0.00001 times 3 is 0.00003.", "what's 5 times 3 plus 2": "5 times 3 plus 2 is 17.",
    "2+3*4": "2 plus 3 times 4 is 14.", "(2+3)*4": "That's 20.", "what's (10 - 4) / (1 + 2)": "That's 2.", "what's 10 divided by 0": "You can't divide by zero.", "5 % of 0": "5 percent of 0 is 0.",
    "multiply 17 by 23": "17 times 23 is 391.", "divide 240 by 6": "240 divided by 6 is 40.", "subtract 5 from 20": "20 minus 5 is 15.", "what does 6 times 7 equal": "6 times 7 is 42.", "what's 2 to the power of 10": "2 to the power of 10 is 1,024.",
    "2^10": "2 to the power of 10 is 1,024.", "what's 2 to the 10th": "2 to the power of 10 is 1,024.", "what is 12 squared": "12 squared is 144.", "what's 4 cubed": "4 cubed is 64.", "square root of 144": "The square root of 144 is 12.",
    "what's the square root of 2": "The square root of 2 is about 1.41.", "what's the square root of 6.25": "The square root of 6.25 is 2.5.", "cube root of 27": "The cube root of 27 is 3.", "what's the cube root of 100": "The cube root of 100 is about 4.64.",
    "what's 5 factorial": "5 factorial is 120.", "what's the remainder of 17 divided by 5": "17 divided by 5 leaves 2.", "17 mod 5": "17 divided by 5 leaves 2.",
    "what's the average of 4, 8 and 12": "The average of 4, 8 and 12 is 8.", "average of 80 and 95": "The average of 80 and 95 is 87.5.", "what's the sum of 3, 4 and 5": "The sum of 3, 4 and 5 is 12.", "what's the difference between 80 and 95": "The difference of 80 and 95 is 15.",
    "what's the product of 6 and 7": "The product of 6 and 7 is 42.",
    "What is the sum of 1,000, 2,000 and 3,000?": "The sum of 1,000, 2,000 and 3,000 is 6,000.", "what's the average of 1,000, 2,000, and 3,000": "The average of 1,000, 2,000 and 3,000 is 2,000.", "the sum of 1,250,000, 2,500.75 and 100": "The sum of 1,250,000, 2,500.75 and 100 is 1,252,600.75.",
    "average of 4,8 and 12": "The average of 4, 8 and 12 is 8.", "what is the sum of 001.25, 002.50 and 003.75": "The sum of 1.25, 2.5 and 3.75 is 7.5.", "What is 1.00001 minus 1?": "1.00001 minus 1 is 0.00001.", "what's the difference between 1.00001 and 1": "The difference of 1.00001 and 1 is 0.00001.", "what's 3.14159 times 2": "3.14159 times 2 is about 6.28.", "square root of 2.00001": "The square root of 2.00001 is about 1.41.",
    "What is the difference of 10 minus 3?": "10 minus 3 is 7.", "what's the difference between ten minus three": "10 minus 3 is 7.", "average of 5, minus 3 and 4": "The average of 5, minus 3 and 4 is 2.", "what's the difference between 5 and minus 5": "The difference of 5 and minus 5 is 10.",
    "What's 10 divided by 1/2?": "That's 20.", "what's 1/2 divided by 1/4.": "That's 2.", "6 divided by 3/4": "That's 8.", "what's 3/4 divided by 2": "3 divided by 4 divided by 2 is 0.375.", "what's 5 times 1/2": "5 times 1 divided by 2 is 2.5.", "100/10/2*3": "100 divided by 10 divided by 2 times 3 is 15."}
SUMS.update({
    "zero point 0000000000001 times 10000000000000": "0.0000000000001 times 10,000,000,000,000 is 1.",
    "what's the sum of minus 1,234.50, 5,678.90 and 1": "The sum of minus 1,234.5, 5,678.9 and 1 is 4,445.4.",
    "sum of 1.5,2.5 and 3.5": "The sum of 1.5, 2.5 and 3.5 is 7.5.",
    "sum of 1,2,3,4 and 5": "The sum of 1, 2, 3, 4 and 5 is 15.",
    "sum of 1.000,50 and 2.000,50": None, "average of 1 200, 2 400 and 3 600": None,
    "sum of 1\u202f250,50 and 2\u202f500,50": None, "sum of 1.000.000 and 2": None,
    "sum of 1,25 and 2,75": None, "average of 1,5 and 2,5": None,
    "what is 10 divided by - 1/2": None, "10 divided by 1 / 2": None, "10 divided by minus 1 / 2": None,
    "what is 10 divided by one/2": None, "what is 10 divided by 1/two": None, "what is 2 to the power of 1 / 2": None,
    "what is 100 / 10 / 2 * 3": "100 divided by 10 divided by 2 times 3 is 15.",
    "10 divided by (-1/2)": "That's minus 20.", "10 divided by 1/0": "You can't divide by zero."})
PERCENT = {
    "15 percent of 80": "15 percent of 80 is 12.", "What's 15% of 84?": "15 percent of 84 is 12.6.", "whats 15 percent of 84": "15 percent of 84 is 12.6.", "fifteen percent of eighty": "15 percent of 80 is 12.", "what's seven and a half percent of 200": "7.5 percent of 200 is 15.",
    "what's 80 plus 20 percent": "80 plus 20 percent is 96.", "80 minus 20%": "80 minus 20 percent is 64.", "80 + 20%": "80 plus 20 percent is 96.", "what's 20 percent off 80": "20 percent off 80 is 64.", "what's 50 increased by 10 percent": "50 plus 10 percent is 55.",
    "20 is what percent of 80": "20 is 25 percent of 80.", "what percent of 80 is 20": "20 is 25 percent of 80.", "what percentage is 1 of 3": "1 is about 33.33 percent of 3.", "what's the percentage increase from 80 to 100": "From 80 to 100 is 25 percent more.",
    "what's the percent change from 100 to 80": "From 100 to 80 is 20 percent less.", "what's 15 percent of $80": "15 percent of $80 is $12.", "15 percent of 64 dollars and 50 cents": None, "what's a 20 percent tip on $45": "A 20 percent tip on $45 is $9, so $54 in all.",
    "20 percent tip on 64.50": "A 20 percent tip on 64.5 is 12.9, so 77.4 in all.", "what's 20% off $59.99": "20 percent off $59.99 is about $47.99.", "what's $90 divided by 4": "$22.50.", "what's 100 divided by 3 dollars": None, "what's $5 divided by 0": "You can't divide by zero.", "what's 12 dollars plus 5 dollars": "$17.", "what's 19.99 euros times 3": "\u20ac59.97.",
    "what's half of 90": "Half of 90 is 45.", "a third of 90": "A third of 90 is 30.", "what's two thirds of 90": "2 thirds of 90 is 60.", "what is three quarters of 80": "3 quarters of 80 is 60.", "3/4 of 80": "3/4 of 80 is 60.", "what's double 45": "Double 45 is 90.",
    "what's half of $25": "Half of $25 is $12.50.",
    "What is half of minus 3 dollars?": "Half of minus $3 is minus $1.50.", "what's 50 percent of minus 1 dollar": "50 percent of minus $1 is minus $0.50.", "what's a third of minus 10 dollars": "A third of minus $10 is about minus $3.33.", "what's 15 percent of minus 80 dollars": "15 percent of minus $80 is minus $12.",
    "what's 10 percent of $3.459": "10 percent of $3.459 is about $0.35.", "what's 2.12345 percent of 100": "2.12345 percent of 100 is about 2.12.",
    "What's 10 dollars divided by 2?": "$5.", "how much is 90 euros divided by 4": "\u20ac22.50.", "what's 10 dollars divided by 2 dollars": None}
UNITS = {
    "how many ounces in a pound": "A pound is 16 ounces.", "How many ounces are there in a pound?": "A pound is 16 ounces.", "convert 5 miles to km": "5 miles is about 8.05 kilometers.", "what's five miles in kilometers": "5 miles is about 8.05 kilometers.", "5km in miles": "5 kilometers is about 3.11 miles.",
    "72 fahrenheit in celsius": "72 degrees Fahrenheit is about 22.2 degrees Celsius.", "what's 20 degrees celsius in fahrenheit": "20 degrees Celsius is 68 degrees Fahrenheit.", "what's 72 degrees in celsius": "72 degrees Fahrenheit is about 22.2 degrees Celsius.", "350\u00b0F in \u00b0C": "350 degrees Fahrenheit is about 176.7 degrees Celsius.",
    "minus 40 celsius in fahrenheit": "Minus 40 degrees Celsius is minus 40 degrees Fahrenheit.", "convert 0 kelvin to celsius": "0 kelvin is minus 273.15 degrees Celsius.", "how many feet in a mile": "A mile is 5,280 feet.", "how many inches in a foot": "A foot is 12 inches.", "how many cm is 5 inches": "5 inches is 12.7 centimeters.",
    "how many inches is 30 cm": "30 centimeters is about 11.81 inches.", "what's 5 foot 11 in cm": "5 feet 11 inches is 180.34 centimeters.", "what's 5'11\" in cm": "5 feet 11 inches is 180.34 centimeters.", "six foot two in centimeters": "6 feet 2 inches is 187.96 centimeters.", "180 cm in feet": "180 centimeters is about 5.91 feet, or 5 feet 11 inches.",
    "what's 150 pounds in kilos": "150 pounds is about 68.04 kilograms.", "70 kg in lbs": "70 kilograms is about 154.32 pounds.", "how many pounds is a stone": "A stone is 14 pounds.", "how many grams in an ounce": "An ounce is about 28.35 grams.", "how many pounds in a ton": "A US ton is 2,000 pounds.", "how many kilos in a tonne": "A metric ton is 1,000 kilograms.",
    "how many cups in a gallon": "A US gallon is 16 US cups.", "how many ounces in a cup": "A US cup is 8 US fluid ounces.", "how many liters in a gallon": "A US gallon is about 3.79 liters.", "how many teaspoons in a tablespoon": "A US tablespoon is 3 US teaspoons.", "8 fl. oz. in ml": "8 US fluid ounces is about 236.59 milliliters.",
    "how many liters in an imperial gallon": "An imperial gallon is about 4.55 liters.", "how many ml in 2 cups": "2 US cups is about 473.18 milliliters.", "60 mph in km/h": "60 miles per hour is about 96.56 kilometers per hour.", "what's 100 kilometers per hour in miles per hour": "100 kilometers per hour is about 62.14 miles per hour.",
    "how many square feet in an acre": "An acre is 43,560 square feet.", "80 square meters in square feet": "80 square meters is about 861.11 square feet.", "50 sq. m in sq ft": "50 square meters is about 538.2 square feet.", "how many acres is 2 hectares": "2 hectares is about 4.94 acres.",
    "how many megabytes in a gigabyte": "A gigabyte is 1,000 megabytes. The way Windows counts, it is 1,024.", "how many bits in a byte": "A byte is 8 bits.", "500 MB in GB": "500 megabytes is 0.5 gigabytes. The way Windows counts, it is about 0.488.",
    "how many seconds in a day": "A day is 86,400 seconds.", "how many minutes in 3 hours": "3 hours is 180 minutes.", "200 minutes in hours": "200 minutes is 3 hours and 20 minutes.", "how many days in 3 weeks": "3 weeks is 21 days.", "how many months in 2 years": "2 years is 24 months.",
    "how many days in a year": "A year has 365 days, and 366 in a leap year.", "how many weeks in a year": "A year has 52 weeks and 1 day, or 2 days in a leap year.", "how many hours are in a year": "A year has 8,760 hours, and 8,784 in a leap year.", "how many days are in February": "February has 28 days, and 29 in a leap year.",
    "how many days are there in march": "March has 31 days.", "how many days in february 2028": "February 2028 has 29 days.", "how many feet does a yard have": "A yard is 3 feet.", "how many meters is a nautical mile": "A nautical mile is 1,852 meters.",
    "Convert 1.23456 km to meters": "1.23456 kilometers is 1,234.56 meters.", "98.65432 fahrenheit in celsius": "98.65432 degrees Fahrenheit is about 37 degrees Celsius.", "Convert -40 Celsius to Fahrenheit.": "Minus 40 degrees Celsius is minus 40 degrees Fahrenheit.", "what's -10 degrees celsius in fahrenheit": "Minus 10 degrees Celsius is 14 degrees Fahrenheit.",
    "Convert a US gallon to liters": "A US gallon is about 3.79 liters.", "convert an imperial gallon to liters": "An imperial gallon is about 4.55 liters.", "Please convert a stone to pounds.": "A stone is 14 pounds.", "what's a nautical mile in km": "A nautical mile is 1.852 kilometers.",
    "Convert 2 pounds 8 ounces to pounds": "2 pounds 8 ounces is 2.5 pounds.", "Convert three pounds and four ounces into pounds.": "3 pounds 4 ounces is 3.25 pounds.", "how many feet is 5 foot 6": "5 feet 6 inches is 5.5 feet.", "how many hours is 2 hours 15 minutes": "2 hours 15 minutes is 2.25 hours.", "how many minutes is one hour and a half": "1.5 hours is 90 minutes."}
DAYS = {
    "what day is March 3rd": "March 3, 2027 is a Wednesday.", "What day of the week is March third?": "March 3, 2027 is a Wednesday.", "what day was July 4th 1976": "July 4, 1976 was a Sunday.", "what day is the 3rd of March 2028": "March 3, 2028 is a Friday.", "what day was march 3rd": "March 3 was a Tuesday.",
    "what day is december thirty first": "December 31 is a Thursday.", "what day is June fifth twenty twenty eight": "June 5, 2028 is a Monday.", "what day will February 29th be": "February 29, 2028 is a Tuesday.", "what day of the week is 2027-03-04": "March 4, 2027 is a Thursday.",
    "how many days until June 5": "162 days until Saturday, June 5, 2027.", "how many days until Easter": "93 days until Easter.", "how long until Halloween": "310 days until Halloween.", "how many days until new year's eve": "6 days until New Year's Eve.", "how many weeks until June 5": "23 weeks and 1 day until Saturday, June 5, 2027.",
    "how many days until Christmas": "Christmas is today.", "how many days until tomorrow": None, "how many days left until New Year": "7 days until New Year.", "when is Easter": "Easter is on Sunday, March 28, 2027.", "when's Easter next year": "Easter is on Sunday, March 28, 2027.", "when was easter this year": "Easter was on Sunday, April 5.",
    "how many days until Christmas next year": "365 days until Christmas 2027.", "what's tomorrow": "Tomorrow is Saturday, December 26.", "when is thanksgiving": "Thanksgiving is on Thursday, November 25, 2027.", "what day is christmas next year": "Christmas is on Saturday, December 25, 2027.", "how many days since March 3": "297 days since March 3.", "how many days between March 3 and June 5": "94 days.", "how many days from March 3 2026 to March 3 2027": "365 days.",
    "how many days between January 5 and March 3 2028": "58 days.", "what's the date in three weeks": "That is Friday, January 15, 2027.", "what day is it in 10 days": "That is Monday, January 4, 2027.", "what date is 45 days from now": "That is Monday, February 8, 2027.", "what will the date be in 2 months": "That is Thursday, February 25, 2027.",
    "what date was it 3 weeks ago": "That was Friday, December 4.", "what is 90 days after March 3": "That is Tuesday, June 1, 2027.", "what's the date": "Today is Friday, December 25.", "what day is it": "Today is Friday, December 25.", "What's today's date?": "Today is Friday, December 25.",
    "what's tomorrow's date": "Tomorrow is Saturday, December 26.", "what day was yesterday": "Yesterday was Thursday, December 24.", "what day is tomorrow": "Tomorrow is Saturday, December 26.", "what week number is it": "It's week 52, counted the ISO way, with weeks that begin on Monday.", "what week is it": "It's week 52, counted the ISO way, with weeks that begin on Monday.",
    "how many days are left in the year": "6 days after today.", "is 2028 a leap year": "Yes, 2028 is a leap year.", "is 1900 a leap year": "No, 1900 was not a leap year.", "when is the next leap year": "The next leap year is 2028.", "How many days from 2028-02-28 to 2028-03-01?": "2 days.", "how many days between 2026-03-03 and 2026-06-05": "94 days.", "what month is it": "It's December 2026.", "what year is it": "It's 2026.",
    "Which weekday is Halloween?": "Halloween is on Sunday, October 31, 2027.", "What weekday is Easter?": "Easter is on Sunday, March 28, 2027.", "What day is March 3rd, 2027?": "March 3, 2027 is a Wednesday.", "What day was July 4th, 1976?": "July 4, 1976 was a Sunday.", "what weekday is New Year's Eve, 2027": "New Year's Eve is on Friday, December 31, 2027.",
    "how many days until June 5, 2027?": "162 days until Saturday, June 5, 2027.", "how many days between March 3, 2027 and June 5, 2027": "94 days.", "what date is 10 days after Christmas Eve": "That is Sunday, January 3, 2027."}
CLOCK = {
    "how long until 5:30": "2 hours and 30 minutes until 5:30 PM.", "how long until 5 pm": "2 hours until 5:00 PM.", "how long until half past two": "11 hours and 30 minutes until 2:30 AM.", "how many minutes until 5:30 p.m.?": "150 minutes until 5:30 PM.", "how long till midnight": "9 hours until 12:00 AM.",
    "how much time is left until 17:45": "2 hours and 45 minutes until 5:45 PM.", "how long until six o'clock": "3 hours until 6:00 PM.", "how long is it from 9:15 to 11:40": "2 hours and 25 minutes.", "how long is it from 10 pm to 6 am": "8 hours.", "how many hours between 9 am and 5 pm": "8 hours.",
    "what time is it": "It's 3:00 PM.", "what's the time": "It's 3:00 PM.", "what time will it be in 45 minutes": "It will be 3:45 PM.", "what time is it in an hour and a half": "It will be 4:30 PM.", "what time is it in 10 hours": "It will be 1:00 AM tomorrow.", "what time was it 20 minutes ago": "It was 2:40 PM.",
    "How long until twelve oh five am?": "9 hours and 5 minutes until 12:05 AM.", "how many minutes until four oh two": "62 minutes until 4:02 PM.", "What time will it be in one hour and a half?": "It will be 4:30 PM.", "What time was it one hour and a half ago?": "It was 1:30 PM.",
    "How long is it between a quarter to noon and 1 pm?": "1 hour and 15 minutes.", "How many minutes from a quarter to noon to 2 pm?": "135 minutes.", "how long is it from a quarter to 3 to ten to 5": "2 hours and 5 minutes.", "how long between 9 am to 5 pm": "8 hours."}
# All of this is for the brain: it is about the window, not over, not certain, or somebody else's question.
BRAIN = """add 5 percent to this cell|type 17 times 23|write 17 times 23|what's 5 plus the total here|divide the bill by 3|what's 17 times|what's 17 times...|what's 17 times 23...|what's 17 times 23 and|what's 17 times 23 -|what's 5 plus|what is|how many ounces in|convert 5 miles|convert 5 miles to
convert this to km|convert 5 miles to km in this cell|what's the total times 3|what's 15 percent of the total|what's 15 percent of that|what's 15 percent of this column|what's the average of these numbers|what's the average of column B|what's the sum of A1 and A2|the sum of 3 and
add 17 and 23|add 5 and 7 to the list|put 17 times 23 in C7|put 45 in C7|search for 17 times 23|google 5 miles in km|copy 17 times 23|what's 17 times 23 in this sheet|what's 17 times 23 on this page|what is 5 plus 3 in the table|set the quantity to 5 plus 3|make that 4 times 5
what's 20 pounds in euros|how many dollars is 5 euros|how much is 100 dollars in euros|convert 50 dollars to pounds|how many euros are in a dollar|what's 15 percent of $80 in euros|what's $5 plus \u20ac3|what's a bitcoin in dollars|what's 5 dollars plus 3|what's 5 pounds plus 3 pounds
what's 24/7|24/7|9/11|what's 9/11|50/50|what's 4x4|4x4|1920x1080|555-1234|555-123-4567|2-1|10-4|what's 3/4|5!|what's 120 over 80|7 up|one two three|click 14|14|seventeen|volume to 30|go to 2:30|skip ahead 30 seconds|page 5 of 80|5 of 80|80 percent|20 percent battery
what's 2 plus 3 times 4|what's 100 minus 10 divided by 2|what's 80 plus 20 percent plus 5|what's 10 percent plus 5 percent|what's 9 to the power of 999999|9^9^9|2^1000|what's 0 to the power of 0|what's the square root of minus 4|what's the square root of 144 plus 5|what's minus 5 squared|what's 200 factorial|999999999999999999 times 9
the average of a hundred and five|what's the average of 5|what's 1.000,50 plus 3|what's 5,3 plus 2|the sum of 1,000,2,000 and 3,000|What is the sum of 1,250,2,500 and 3,750?|the average of 2,450,4,600 and 5,250|the sum of 10,250,30 and 5|what's 20 - 5 celsius in fahrenheit|how many days from 2028-02-30 to 2028-03-01|what's twenty, five times 3|what's seventeen twenty three plus 1|((((|what's (5 + 3|what's 5 + 3)|5 + + 3|what's 5 plus 3 minus|import os|__import__('os')|what's 5 plus x|solve x plus 5 equals 7
how many ounces in a can|how many cups in a pound|how many grams in a cup|how many ounces in a pound of gold|how many grams in a cup of flour|how many days in a month|how many weeks in a month|how many pounds in a gallon|how many feet are on this page|how many inches is my screen|how many kilometers to Berlin|how many miles is it to Oslo
how many files are in this folder|how many minutes left|how many minutes are left in this video|how many hours is that|how many pounds should I lose|5 feet|5k in miles|what's 72 in celsius|what's 5 Gb in MB|minus 500 celsius in fahrenheit|minus 5 miles in km|what's the temperature in celsius|miles in km|how many calories in an ounce
how many days until the meeting|how many days until my birthday|how many days until the deadline|how many days until payday|how long until Friday|how many working days until June 5|how many business days between March 3 and June 5|how many days until June 31|what day is February 30th|what day is 3/4|what day is 03/04/2027|when is mother's day|when is the next holiday|what day is orthodox easter
how many days between January 5 and March 3|what day is it in this calendar|what's the date in this document|what's the date on this invoice|what's the date of the invoice|what day is the meeting|what's the date next Friday|what day is Sam's birthday|move it to March 3rd|put March 3rd in the date field|remind me on March 3rd|when is Easter in Greece|what day is Easter break
how long until 5|how long until the timer rings|how long until it's done|how long until sunset|how long is left|how long from 9 to 5|how long is it from 11:30 to 2:15|how long until 2030|how long until 25:30|what time is it in Tokyo|what time is it in New York|what time is 5 pm in London|what time is the meeting|what time is it on this clock|what time will it be there in 3 hours
how many people live in Berlin|what's the year on this coin|when is it|what year is this car|what month is it due|what week is the exam|is it a week|is 2028 a good year|in three weeks|tomorrow|today|what's new today|what's on today|half of it|a third|double it|double 45|triple 20|twice|double click the first row|set a timer for 10 minutes|wake me at 5:30
read me 5 plus 3|say 17 times 23|what's the answer to 5 plus 3 on the quiz|"17 times 23"|he said 5 plus 3|what's 5 plus 3. Write it in C7.|what's 5 plus 3, and write it down|what's 5 plus 3 or 4|is 5 plus 3 8|why is 5 plus 3 8|five guys|one plus|open one plus one|catch 22|route 66 minus|7 eleven|formula 1|windows 11
what's two million and a half times 2|what's a hundred and a half times 2|what's two dozen and a half plus 1|a hundred and a half miles in km|how many MB in a Gb|how many Mb are in a GB
what's the average of 10 minus 4|the sum of 10 minus 3 and 2|what's the difference between 100 minus 20 percent|what's 10 / 5/2|what's 2 to the power of 1/2|10 divided by minus 1/2|convert a pdf to word|convert a pound to pounds|convert a month to days|convert 2 pounds 8 to pounds|what weekday is the meeting|what day is March 3, 27
how long is it from 9 am to 9 am|how many hours from 10 to noon and 5 to 9 pm|how long is it from ten to five to six|how long is it from 9 to noon|how long until twelve oh
was ist 17 mal 23|wie viel ist 15 Prozent von 80|cu\u00e1nto es 5 por 3|combien font 5 fois 3|quanto fa 5 per 3|wie viele Tage bis Ostern|qu\u00e9 d\u00eda es hoy""".replace("\n", "|").split("|")


def answers():
    seen = 0
    for name, table in (("sums", SUMS), ("percent", PERCENT), ("units", UNITS), ("days", DAYS), ("clock", CLOCK)):
        for text, want in table.items():
            got = sums.answer(text, NOW, "-US"); seen += want is not None
            check(f"{name}: {text}", got == want, got)
    for text, want in (("convert .5 hours to minutes", "0.5 hours is 30 minutes."),
                       ("How many minutes in .5 hours?", "0.5 hours is 30 minutes."),
                       ("what time is it in .5 hours", "It will be 3:30 PM."),
                       ("convert .25 hours to minutes", "0.25 hours is 15 minutes.")):
        for request in (text, reflex.gist(text)):
            got = sums.answer(request, NOW, "-US")
            check(f"the decimal stays in {text}", got == want, (request, got))
    check("a stray point before a word still joins the sentence", reflex.gist("right, cool .Um, go back") == "Um, go back")
    check("at least 150 answers", seen >= 150, seen); print(f"   {seen} answers")


def brain():
    for text in BRAIN:
        got = sums.answer(text, NOW, "-US"); check("for the brain: " + text, got is None, got)
    check("at least 80 of them", len(BRAIN) >= 80, len(BRAIN)); print(f"   {len(BRAIN)} for the brain")
    for text in [t for table in (SUMS, PERCENT, UNITS, DAYS, CLOCK) for t, want in table.items() if want]:       # nothing of it is swallowed when it is only a part of what he says
        for more in (text.rstrip("?=. ") + " of the selected cells", "type " + text, "write down " + text, text.rstrip("?=. ") + " and", text.rstrip("?=. ") + "...", "in this sheet, " + text, text.rstrip("?=. ") + " in this table"):
            got = sums.answer(more, NOW, "-US"); check("more than the question: " + more, got is None, got)


def lands():
    for text, land, want in (("how many liters in a gallon", "-GB", "An imperial gallon is about 4.55 liters."), ("how many ounces in a pint", "-GB", "An imperial pint is 20 imperial fluid ounces."), ("how many liters in a us gallon", "-GB", "A US gallon is about 3.79 liters."),
                             ("how many liters in a gallon", "-DE", "A US gallon is about 3.79 liters."), ("how many ounces in a pound", "-GB", "A pound is 16 ounces."), ("how many ml in a cup", "-GB", None), ("how many pounds in a ton", "-GB", None), ("when is thanksgiving", "-CA", None), ("when is Easter", "-GR", None),
                             ("how many ounces in a pint", "-US", "A US pint is 16 US fluid ounces.")):
        got = sums.answer(text, NOW, land); check(f"{text}, Windows set to {land}", got == want, got)
    for y, m, d in ((2024, 3, 31), (2025, 4, 20), (2026, 4, 5), (2027, 3, 28), (2038, 4, 25), (1961, 4, 2), (2008, 3, 23)): check(f"Easter {y}", sums.easter(y) == dt.date(y, m, d), sums.easter(y))
    for now, text, want in ((dt.datetime(2027, 1, 31, 9), "what's the date in a month", None), (dt.datetime(2027, 1, 1, 9), "what week number is it", "It's week 53, counted the ISO way, with weeks that begin on Monday."), (dt.datetime(2027, 1, 1, 9), "how many days until Christmas", "358 days until Christmas."),
                            (dt.datetime(2026, 12, 24, 9), "how many days until Christmas", "1 day until Christmas."), (dt.datetime(2026, 12, 31, 9), "how many days are left in the year", "None, today is the last day of the year."), (dt.datetime(2026, 12, 25, 17, 30), "how long until 5:30", "12 hours until 5:30 AM."),
                            (dt.datetime(2026, 12, 31, 22), "how long until New Year", "2 hours until New Year."), (dt.datetime(2026, 12, 31, 22), "how many days until New Year", "1 day until New Year."), (dt.datetime(2027, 4, 1, 9), "what is 90 days after March 3", "That is Tuesday, June 1."), (dt.datetime(2027, 4, 1, 9), "what is 10 days after March 3", "That is Monday, March 13, 2028.")):
        got = sums.answer(text, now, "-US"); check(f"{text}, on {now}", got == want, got)

    if hasattr(time, "tzset"):                      # Windows cannot change its zone for one program
        was = os.environ.get("TZ"); os.environ["TZ"] = "America/New_York"; time.tzset()
        for now, text, want in ((dt.datetime(2027, 3, 14, 1), "how long until 2:30 am", None), (dt.datetime(2027, 3, 14, 1), "how long until 6 am", "4 hours until 6:00 AM."), (dt.datetime(2026, 11, 1, 0, 30), "how long until 6 am", "6 hours and 30 minutes until 6:00 AM.")):
            got = sums.answer(text, now, "-US"); check(f"the clocks change: {text}, on {now}", got == want, got)
        os.environ.pop("TZ") if was is None else os.environ.update(TZ=was); time.tzset()


def guide():
    """What the guide says one can ask is answered."""
    lines = [x for x in (LAB.parent / "docs" / "COMMANDS.md").read_text("utf-8").splitlines() if x.startswith("- **") and "times 23" in x or x.startswith(("- \"How many ounces", "- \"How many days until"))]
    said = [s for x in lines for s in re.findall(r'"([^"]+)"', x)]
    check("the guide has them", len(said) >= 9, said)
    for text in said: got = sums.answer(text, NOW, "-US"); check("the guide: " + text, got, got)


def path():
    """The way his words take in the app: asked while he talks, and then answered."""
    me = Fake(goal="", open=False); host = Fake(terppilot=me); s = sums.Sums(host)
    step = s.quick("what's 17 times 23", None); check("a step of its own, said aloud", step and step["do"] == "sums" and step["aloud"], step)
    check("and its answer", s.serve(step, None) == "17 times 23 is 391.")
    check("the planner has no word of it", sums.Sums.PROMPT == "" and hosts.ADDONS["sums"] == "Sums")
    me.goal = "what's 17 times 23 and open YouTube"
    try: s.serve(step, None); check("with more in it all of it is the brain's", False)
    except pilot.Unsure: check("with more in it all of it is the brain's", True)
    me.goal = ""
    me.open = True; check("a bare sum may be his answer to a question of ours", s.quick("12 plus 3", None) is None and s.quick("15 percent of 80", None) is None and s.quick("what's 12 plus 3", None)); me.open = False
    check("and in the calculator it is for the window", s.quick("12 plus 3", Fake(app="CalculatorApp.exe")) is None and s.quick("12 plus 3", Fake(app="chrome.exe")))
    reflex.EXTRA[:] = [lambda text: bool(s.quick(text, None))]
    check("his ears take it for finished", reflex.shaped("what's 17 times 23") and not reflex.shaped("what's 17 times") and not reflex.shaped("what's 17 times 23 and open YouTube"))
    reflex.EXTRA.clear()
    for text in ("what's 17 times 2", "what's seventeen times twenty", "what's 17 times two hundred", "volume to thirty"): check("while it is still being written it may be half a number: " + text, reflex.half(text))
    code, tongue.code = tongue.code, "de"; check("in another language nothing is touched", not [t for t in (*SUMS, *UNITS, *DAYS) if s.quick(t, None)]); tongue.code = code
    t = time.perf_counter(); [sums.answer("open the second invoice and tell me what day it is due and how many items are on it", NOW, "-US") for _ in range(300)]; ms = 1000 * (time.perf_counter() - t) / 300; check("any other sentence costs well under two milliseconds", ms < 2, ms)
    t = time.perf_counter(); [sums.answer(x, NOW, "-US") for x in ("9" * 150, "1 " * 80, "two hundred " * 13, "(" * 150, "5 plus " * 22, "average of " + "5 " * 70, "-" * 150)]; check("nothing makes it think for long", time.perf_counter() - t < .5, time.perf_counter() - t)


def whole():
    """The whole way through the hands, with a brain that only notes that it was asked."""
    def run(goal):
        asked, spoke = [], lambda *a, **k: asked.append(1) or dict(final='{"do":"answer","say":"From the brain."}', first=None, ms=1)
        me = pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), Fake(ask=spoke, drop=lambda: None, model="x", swift=False), lambda *a: False)
        window = Fake(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window.", title="", app="x.exe", blind=False)
        host = Fake(said=goal, terppilot=me, push=lambda **k: None, say=lambda *a, **k: None, private=lambda: None, log=lambda *a, **k: print("  ", k.get("text")), draw=Fake(touch=lambda *a, **k: None, untouch=lambda: None), shell=lambda *a, **k: None)
        s = sums.Sums(host); host.addons = dict(sums=s); host.owner = lambda do: s if do == "sums" else None; host.quick = lambda text, win: hosts.Host.quick(host, text, win); me.host = host
        desk = Fake(describe=lambda w: "", current=lambda: window, go=lambda *a: window, open=lambda a: window, has=lambda n: False, running=lambda n: None, elsewhere=lambda *a: None)
        try: return me.run(goal, window, 4, desk, []), asked
        except Exception as e: return dict(status=repr(e), say="", calls=1, steps=[]), asked
    r, asked = run("What's 17 times 23?"); check("a request: answered with no model", r["status"] == "done" and r["say"] == "17 times 23 is 391." and r["calls"] == 0 and not asked, r)
    check("the step says that it is to be told aloud", any(x.get("do") == "sums" and x.get("aloud") for x in r["steps"]), r)
    for text in ("What's 5 plus the total here?", "Add 5 percent to this cell", "What's 17 times 23 and open YouTube"): r, asked = run(text); check("the brain is asked: " + text, asked and "391" not in r["say"], (r, asked))


for part in (answers, brain, lands, guide, path, whole):
    print(f"-- {part.__name__}"); part()
print(f"{good} passed, {bad} failed"); sys.exit(bool(bad))
