"""What people say with something marked. rewrite_test.py counts how many of each the rules take for what it is.

  ORDERS   about the marked text: it has to be changed. Written down before the rules for them, and never made to fit
  WORDS    to stand there instead of it: they have to be typed
  FRESH_ORDERS, FRESH_WORDS   a second set, written after the rules, to see how those do with sentences they were not made for
Every line is about this text, unless a test says otherwise. One that names something in it ("change Thursday to Friday") is an order only because it stands there.
"""
TEXT = "Hi Sam, can we meet on Thursday at 4:30 pm? I have 3 questions about the budget. The printer is broken again, so please bring a copy."

ORDERS = """fix the typos
make it sound less passive aggressive
cut this in half
turn it into a numbered list
say it like I'm talking to a customer
add a thank you at the end
take out the second sentence
make the last part a question
expand on this a bit
make this sound more natural
make it sound like a human wrote it
can you shorten this a little
make this two sentences
turn this into three bullet points
give me a shorter version
give me a better version of this
give this a friendlier tone
make the tone friendlier
make the first sentence shorter
make the ending stronger
make the opening more interesting
rewrite the last sentence
rewrite the first paragraph
rephrase the second sentence
shorten the last paragraph
simplify the language
translate the last sentence to German
explain this in simpler terms
explain it like I'm five
write this for a five year old
dumb it down
dumb this down a bit
spell out the numbers
spell out the abbreviations
add some emojis
add a smiley at the end
remove the emojis
add a sentence about the invoice at the end
add that I'm on vacation next week
mention that the invoice is attached
add a line thanking them
start with a greeting
start it with hello
end it with a question
end with best regards
sign it off with kind regards
put a greeting at the top
put my name at the end
put a comma after Sam
put Thursday in bold
bold the first line
make Thursday bold
make the date bold
put the date first
move the last sentence to the top
move the question to the end
swap the first two sentences
swap the order of the sentences
split this into two paragraphs
split it up into shorter sentences
break this up into paragraphs
break it up a bit
merge these into one sentence
combine these sentences
combine it into one paragraph
make this one paragraph
make it one sentence
get rid of the last line
get rid of the fluff
cut the fluff
remove the jargon
less jargon
fewer words
use fewer words
use shorter sentences
use active voice
put it in the past tense
change it to past tense
make it past tense
change this to third person
write it in the first person
make this gender neutral
make it more inclusive
make it sound less robotic
make it sound less desperate
don't sound so desperate
don't be so formal
not so formal
not as harsh
less formal and shorter
a bit friendlier but still professional
friendlier, but keep it short
keep it professional but make it warmer
make it polite but firm
be more direct
be nicer
sound more confident
sound less angry
get to the point faster
get to the point
make it more to the point
tighten this up
tighten it up a bit
polish this
polish this up
polish it a little
improve this
improve the wording
improve the flow
make it flow better
make this read better
fix the grammar
fix my grammar
fix my English
fix the English
correct the English
correct my spelling
correct the punctuation
check the spelling
check this for mistakes
check this for typos
proofread this
proofread it please
any typos in here
are there any mistakes in this
clean up the formatting
fix the formatting
format this nicely
format this as a list
format it as an email
turn this into an email
make this an email
write this as an email
make it a tweet
make this fit in a tweet
make it fit in one line
make it under 100 characters
keep it under 280 characters
make this about half as long
make it twice as long
make it a third shorter
cut it by a third
trim this by half
trim it a bit
trim the fat
make this into a table
put this into a table
put this in a table with two columns
sort these by date
sort the list alphabetically
put these in alphabetical order
alphabetize this list
number these
number the points
turn the bullets into sentences
turn the list into a paragraph
make this a paragraph instead of a list
write this as a paragraph
no bullets
no bullet points please
without the emojis
without the greeting
same thing but shorter
same but in Spanish
the same thing in German
say the same thing but nicer
say that in Spanish
how do you say this in French
what's this in German
translate
translate to English
translate this into proper German
make it sound more British
make it American English
use British spelling
use American spelling
use the informal you
make this more concise
condense this to one paragraph
summarize
summarize this in three bullet points
sum this up
sum this up in a sentence
give me the short version
give me a summary
tldr this
write a summary of this
write a headline for this
come up with a title for this
find a better word for broken
find a better word for this
use a different word for broken
use another word for broken
another word for broken
replace broken with not working
change broken to out of order
change the time to five
change the day to Friday
change the greeting to dear Sam
replace the greeting with hello
take out the word again
drop the bit about the printer
leave out the budget part
delete the last sentence
delete the part about the printer
lose the last sentence
make it all lowercase
make this all caps
capitalize the first letters
capitalize every word
make it title case
sort these lines
remove the blank lines
remove the line breaks
put quotes around this
put this in quotes
write out the date
write this from the perspective of the customer
rewrite this for a customer
rewrite this for LinkedIn
make this suitable for LinkedIn
adapt this for a younger audience
tailor this to a customer
make it easier to understand
make this clearer
clarify this
clarify the second sentence
soften this
soften the last sentence
soften the tone a bit
tone it down a notch
tone this down please
take the edge off
make it less wordy
make it pop
spice it up a bit
jazz it up
make it more exciting
make this sound smarter
make me sound smarter
make me sound less annoyed
make it sound like I care
add more detail
add more details about the printer
elaborate a bit
elaborate on the second point
expand the last sentence
go into more detail
make it rhyme
make it a haiku
write it like Shakespeare
as a pirate
write it in the style of Hemingway
undo the capitals
repeat that but shorter
could you please make this sound a bit more professional
I need this to be shorter
I want it to sound friendlier
this needs to be shorter
this should be more formal
this is too long, shorten it
it's too formal, make it more casual
too long, make it shorter
okay now make it a bit longer
hey can you fix the spelling here
just fix the typos, nothing else
only fix the grammar and leave the rest
fix the typos but don't change anything else
count the words
how many words is this""".split("\n")

WORDS = """Let's make it Thursday
short answer, no
fix the sink before Monday
Translate it yourself
Make it quick
Make it stop
Make it a double
Make it two coffees
Make it happen
Make it count
Make it work somehow
Make that two
Make it official
Make it to the party if you can
Make this your priority
Make this the last time
Make yourself at home
Make sure it's ready
Make a list of what we need
Make a reservation for two
Make the bed
Make the call
Make the most of it
Make the check out to Anna
Better late than never
Better safe than sorry
Much better than last year
Shorter days are coming
Shorter than I thought
Simple as that
Short and sweet
Long story short, I quit
Too long, didn't read it
Polite as ever
More or less
More coffee please
More to come
More details tomorrow
Less is more
Less than an hour
Spanish class at six
Spanish omelette with onions
In German class today
English is my second language
French fries and a cola
German engineering
Italian food tonight
Translate that for me when you get home
Can you translate the letter for my mother
Fix it yourself
Fix the printer
Fix the door and the window
Fix the bug in the checkout
Fix the date with the dentist
Correct me if I'm wrong
Correct, that was me
Check the mail
Check the numbers with Anna
Check this out
Check with the bank first
Clean up the kitchen
Clean up after yourself
Clean this up before mom gets home
Cut the cake at three
Cut the grass
Cut it out
Cut the red wire
Cut him some slack
Cut the budget by ten percent
Drop it
Drop the kids off at school
Drop the package at the door
Drop by any time
Remove the old lamp
Remove your shoes
Remove the lid and stir
Remove him from the group
Delete the app
Delete my account please
Delete my number
Add milk and eggs
Add him to the group
Add two eggs and stir
Add salt to taste
Add it to my calendar
Add a chair for Tom
Put it on the table
Put it in the fridge
Put it in writing
Put it on my tab
Put it back where you found it
Put the kettle on
Put the dog out
Put that in the budget
Put me on the list
Turn it up
Turn it on again
Turn the lights off
Turn this car around
Turn left at the second light
Turn it over to the police
Turn in the report by Friday
Change the filter
Change the locks
Change the subject
Change your password
Change of plans
Change trains in Leeds
Switch it off
Switch seats with me
Replace the filter every month
Replace the tires
Swap shifts with Tom
Use the back door
Use the blue one
Use your words
Use more salt
Use less water
Keep it
Keep it simple
Keep it up
Keep it in the fridge
Keep the change
Keep me posted
Keep the door closed
Write it on the board
Write to the landlord
Write a letter to grandma
Write me when you land
Say hi to your mother
Say it again
Say it to my face
Say what you want
Sum it up at the meeting
Sort it out with Tom
Sort the laundry
Sort the trash before Friday
Number one on the list
Number 12 is open
Number of guests
Summary of the meeting
Summarize the meeting for me tomorrow
Title to be decided
Question for you
A question about the invoice
A table for four please
A table by the window
A list of names
Two sentences were missing
Two words, no way
One line of code
Three paragraphs are due on Monday
Half the price
Half as many
Double the order
Expand into new markets
Expand the team next year
Improve sales by ten percent
Polish the silver
Polish my shoes
Format the hard drive
Trim the hedge
Trim the beard
Tighten the screws
Break it to him gently
Break the ice
Split the bill
Split it with your sister
Combine the flour and the sugar
Merge the branch tomorrow
Move the couch
Move it to Friday
Move the meeting to Friday
Move over
Start with the hard part
Start the car
Start at nine
End of story
End the call
Get to the airport by six
Get rid of the old couch
Get the kids
Get it over with
Give me a call
Give me a break
Give me a second
Give it to Tom
Give this to your sister
Take out the trash
Take the second exit
Take it easy
Take it or leave it
Leave it on the porch
Leave out the back door
Lose the attitude
Lose the tie
Be there at nine
Be nice to your sister
Be careful
Be more careful next time
Sound good
Sounds better
Sounds like a plan
Don't be late
Don't sound the alarm
Don't make it worse
No, thanks
No problem
No emails today
Not so fast
Not as far as I know
Not bad
Same time tomorrow
Same here
The same as last time
Without a doubt
Without you I'd be lost
How many people are coming
How do you know
What's this about
What's this in the fridge
Explain that to the boss
Explain it to me tomorrow
Find a better place
Find a parking spot
Another word and I'm leaving
Another coffee
Mention it to Anna
Count me in
Count the chairs
Capital letters are not needed there
Caps are on sale
Quotes from the meeting
Title of the book
As a teacher I disagree
As a gift
To Spain
In a list somewhere
In other news
In short, yes
In capital cities
As soon as you can
Friendly reminder
Formal dress required
Professional help
Confident and ready
This is too expensive
This should be enough
This needs to be fixed
This needs to stop
I need this by Friday
I want it back
I want this to work
Rewrite the contract by Monday
Shorten the pants
Lengthen the sleeves
Number them tomorrow
Rest of the text follows
Edit the video
Undo the damage
Repeat after me
Go into the house
Clarify that with legal
Adapt or die
Soften the butter
Spice up the soup
Bold move
Bold and beautiful
Thank you at the end of the day
Bullet points are on the slide
Can you fix it
Can you fix the car
Could you check the oven
Please check the door
Please bring the invoice
Please add me
I need two sentences from you
A bit louder
A little later
A bit more than fifty
Even better
Even longer than last time
Longer, if possible
Warmer than yesterday
Colder tonight
Funny you ask""".split("\n")

FRESH_ORDERS = """make the whole thing shorter
can we make this sound friendlier
make it a little more upbeat
make it sound like it's from a real person
rewrite it so my grandma understands it
rewrite this without the word again
write it more casually
write that more clearly
shorten it to three sentences
cut it to 200 words
shave off a few words
lose about half of it
make it even shorter
that's too stiff, loosen it up
this is too wordy, trim it down
loosen it up a bit
warm it up a little
cool it down a bit
make it less of a rant
make the request clearer
make the question sound nicer
make the last line punchier
turn that into a question
turn this into a polite request
turn this into a to do list
turn it into a haiku
turn my notes into full sentences
turn these notes into an email
make these full sentences
write this out as full sentences
put it in full sentences
fix the capitalization
fix the commas
fix all the mistakes
fix spelling mistakes
correct any errors
correct this
please correct my grammar
spell check this
get rid of the typos
translate this into French please
translate that to Dutch
translate it back to English
put this into Italian
now in Portuguese
and now in English
can I have this in Polish
give me that in Japanese
write it in simple English
use easier words
use a more professional tone
use a softer tone
use a table
use bullet points instead
bullet points instead of sentences
drop the greeting
drop the emojis
remove the first sentence
remove the part about the budget
remove everything after the question
remove the word please
take the last sentence out
take out the exclamation marks
cross out the second sentence
leave out the last part
add a friendly closing
add a subject line
add a title
add a short intro
add an apology at the start
add emojis
add please at the end
add a line break after the first sentence
add a sentence that says I will call tomorrow
insert a paragraph break before the printer part
say thanks at the end
begin with a joke
open with a question
finish with a call to action
close with best wishes
make Sam all caps
put the word budget in italics
underline Thursday
change Sam to Tom
change broken to not working
change 4:30 to 5
swap Thursday and Friday
replace budget with costs
replace again with once more
call it a scanner instead of a printer
say appointment instead of meeting
a synonym for broken
reorder the sentences
put the printer part first
start with the printer
make this easier to read
make it more readable
make it scannable
make it sound urgent but polite
make it sound less like AI
less like a robot
more like me
a lot shorter
way shorter
not so long
a tiny bit longer
in a nicer tone
with fewer words
in one sentence
as a list
as bullet points please
convert to bullet points
lowercase please
how many characters is that
word count""".split("\n")

FRESH_WORDS = """Let's make it five
Let's make it official
Let's keep it short today
Make it Friday if you must be there
Make it nice and warm
Make it fit in the trunk
Make him an offer
Make some noise
Make time for lunch
Make me a sandwich
Make sure the list is complete
Make the table bigger
Make an appointment
Turn the page
Turn it into cash
Turn up on time
Turn the key slowly
Turn off the printer
Write back soon
Write your name here
Write three pages a day
Rewrite history
Put your name on the list
Put the milk back
Put the budget on hold
Put it all on red
Put a sock in it
Put a ring on it
Put a chair next to the door
Add a new user
Add another chair
Add pepper
Add the invoice to the folder
Add that to the bill
Add a note to the package
Remove the batteries
Remove the word from the lock screen
Remove the printer from the office
Remove all the chairs
Drop the ball
Drop the budget file in the folder
Drop your bags
Take out a loan
Take the bus
Take a break
Take the printer upstairs
Cut the paper in half
Cut the bread
Cut the crap
Lose weight
Leave the keys
Leave a message
Leave the printer on
Keep the receipt
Keep it to yourself
Keep it under the bed
Keep Thursday free
Fix dinner
Fix the roof
Fix the printer before Thursday
Correct answer
Correct the invoice amount with Sam
Check the budget
Check the grammar book
Check this box
Check for updates
Clean the printer
Clean copy attached
Change the battery
Change Sam's flight
Change the date in the system
Change is good
Replace Sam on Thursday
Replace the printer
Replace the ink with a new one
Swap the printers
Move the printer to the hall
Move the boxes to the end of the hall
Start over
Start the printer
Begin at nine
End the meeting on time
Finish the report
Finish your homework
Open with care
Open the second door
Close the deal
Close the window
Combine business and pleasure
Join us on Thursday
Join the call
Merge into the left lane
Split up
Sort of
Sort the mail
Number one priority
Count on me
Count to ten
Bold colors only
Highlight of my week
Underline of the page
Say hello to Sam
Say thanks to Sam
Say no more
Say please
Give me the budget
Give me a hint
Give this a try
Give it some time
Give the short version to Anna
Explain yourself
Explain the budget to Sam
Find a better printer
Find another one
Use the printer upstairs
Use a different printer
Use a table by the window
Use code SAVE at the checkout
Come up with a plan
Sound the horn
Be more patient
Be direct with him
Don't be so sure
Don't be too long
Don't be mad
Not so sure
Not too bad
More budget, please
More questions than answers
Less sugar
No printer today
No greeting, nothing
Without the printer we are lost
Shorter hours for everyone
A shorter route
A nicer day
A summary would help
Same printer as last year
The same but in blue
In a nice restaurant
In English class
In three words, I love you
In a minute
As a friend
As a list price it's fine
As short as possible
Like a boss
Like I said
Easier said than done
Too much
Too late, sorry
Too expensive, find another one
This is too much, take some
Longer than a week
Simple question
Simple plan
Formal complaint
Polite reminder
Expand the search
Elaborate plan
Improve your posture
Polish food
Translate for us at the airport
Format the USB stick
Tone deaf
Title fight tonight
Question everything""".split("\n")
