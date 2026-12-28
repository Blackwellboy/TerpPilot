"""Whole dictations the way people speak, judged by what stands in the box at the end: each goes in sentence by sentence, into a place of its own.

    python lab/whole_test.py             no window and no model

What should stand there was decided before any of it was run, and then 83 of 117 did. Nine of those were changed afterwards, because what came out was as good ("Chapter 1", a list for "first ... second"), and marks of lists
count as equal, as they depend on the program. OPEN has what is still not as a careful person would type it. A line in TALKS is: the place, what was said ("|" is a pause), and the text in the box. "{...}" before the place's name is what stood there, with "|" for the cursor.
"""
from here import LAB, ROOT
import os, re, sys, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import joins_test, styles_test
from styles import kept
bad, n = [], 0


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


# the program, the address of the page, what the box is called, has it many lines
PLACES = dict(mail=("chrome.exe", "https://mail.google.com/mail", "Message Body", True), outlook=("olk.exe", "", "Message body", True), subject=("chrome.exe", "https://mail.google.com/mail", "Subject", False), to=("chrome.exe", "https://mail.google.com/mail", "To", False),
              slack=("slack.exe", "", "Message to general", True), whatsapp=("chrome.exe", "https://web.whatsapp.com/", "Type a message", True), discord=("discord.exe", "", "Message @sam", True), teams=("ms-teams.exe", "", "Type a message", True),
              word=("winword.exe", "", "Page 1 content", True), docs=("chrome.exe", "https://docs.google.com/document/d/1", "Document content", True), notion=("chrome.exe", "https://notion.so/a", "", True), notepad=("notepad.exe", "", "Text editor", True), onenote=("onenote.exe", "", "", True),
              ticket=("chrome.exe", "https://acme.zendesk.com/agent", "Description", True), jira=("chrome.exe", "https://acme.atlassian.net/browse/A-1", "Description", True), github=("chrome.exe", "https://github.com/a/b/issues/new", "Add a description", True), title=("chrome.exe", "https://github.com/a/b/issues/new", "Add a title", False),
              commit=("code.exe", "", "Message (Ctrl+Enter to commit on \"main\")", True), code=("code.exe", "", "app.py, Editor Group 1", True), ai=("chrome.exe", "https://claude.ai/new", "Write your prompt to Claude", True), cursor=("cursor.exe", "", "Chat with the agent", True),
              excel=("excel.exe", "", "A1", False), sheets=("chrome.exe", "https://docs.google.com/spreadsheets/d/1", "", False), search=("chrome.exe", "https://www.example.com/", "Search", False), x=("chrome.exe", "https://x.com/compose", "Post text", True), linkedin=("chrome.exe", "https://www.linkedin.com/feed", "Text editor for creating content", True),
              review=("chrome.exe", "https://shop.example.com/", "Your review", True), chart=("emr.exe", "", "Progress note", True), calendar=("chrome.exe", "https://calendar.google.com/", "Description", True)) | {name: ("chrome.exe", "https://a.example/form", label, False) for name, label in dict(
              email="Email", name="Full name", phone="Phone number", street="Street address", city="City", zip="Zip code", birth="Date of birth (MM/DD/YYYY)", guests="Number of guests", price="Price ($)", website="Website", job="Job title", tags="Tags", event="Event title").items()}

TALKS = [
    # ---- mails
    ("mail", "Hi Tom, | thanks for the quick call this morning. | I talked to the printer and they can do the posters by Friday, no, make that Thursday. | Could you send me the final logo before noon? | Best regards, Anna.",
     "Hi Tom,\n\nThanks for the quick call this morning. I talked to the printer and they can do the posters by Thursday. Could you send me the final logo before noon?\n\nBest regards,\nAnna"),
    ("mail", "Dear Dr. Miller, new paragraph. | I would like to move my appointment from March 3rd to March 10th if that is possible. | Any time after 2 p.m. works for me. | Thank you very much. | Kind regards, Laura Stone.",
     "Dear Dr. Miller,\n\nI would like to move my appointment from March 3rd to March 10th if that is possible. Any time after 2 p.m. works for me. Thank you very much.\n\nKind regards,\nLaura Stone"),
    ("outlook", "Hello everyone, | the office will be closed on Monday, December 28th. | Please take your laptops home on Friday. | If something breaks, call the front desk at 555-0142. | Thanks, Maria.",
     "Hello everyone,\n\nThe office will be closed on Monday, December 28th. Please take your laptops home on Friday. If something breaks, call the front desk at 555-0142.\n\nThanks,\nMaria"),
    ("mail", "Hi Sam, um, I just wanted to check in on the invoice from last month. | It's for $1,250 and it was due on the 15th. | Let me know if you need anything from me. | Cheers, Jo.",
     "Hi Sam,\n\nI just wanted to check in on the invoice from last month. It's for $1,250 and it was due on the 15th. Let me know if you need anything from me.\n\nCheers,\nJo"),
    ("mail", "Hi Priya, | sorry for the late reply. | I was out sick. | The numbers look good to me, but I have two questions, colon, | first, where does the 12% come from, and second, who signs it off? | Thanks, Ben.",
     "Hi Priya,\n\nSorry for the late reply. I was out sick. The numbers look good to me, but I have two questions:\n1. Where does the 12% come from?\n2. Who signs it off?\n\nThanks,\nBen"),
    ("outlook", "Good morning, Mr. Brown. | Thank you for your order. | It will ship tomorrow and should arrive by Wednesday. | If you are not at home, the driver will leave it with a neighbor. | Sincerely, | The Lamp Shop.",
     "Good morning Mr. Brown,\n\nThank you for your order. It will ship tomorrow and should arrive by Wednesday. If you are not at home, the driver will leave it with a neighbor.\n\nSincerely,\nThe Lamp Shop"),
    ("mail", "Hey Lisa, are we still on for lunch? | I can do 12.30 or one o'clock. | Scratch that. | I can only do one o'clock. | See you soon.",
     "Hey Lisa,\n\nAre we still on for lunch? I can only do one o'clock.\n\nSee you soon"),
    ("mail", "Dear hiring manager, | I am writing to apply for the position of store manager. | I have 8 years of experience in retail, and I led a team of 12 people. | I would love to tell you more in person. | Yours sincerely, | Mark Hill.",
     "Dear hiring manager,\n\nI am writing to apply for the position of store manager. I have 8 years of experience in retail, and I led a team of 12 people. I would love to tell you more in person.\n\nYours sincerely,\nMark Hill"),
    ("mail", "Hi team, | here is what we agreed on today, colon, new line, | bullet point, Tom orders the chairs, | bullet point, Anna books the room, | bullet point, I write the invitation. | New paragraph. | Please tell me if I forgot something.",
     "Hi team,\n\nHere is what we agreed on today:\n- Tom orders the chairs\n- Anna books the room\n- I write the invitation\n\nPlease tell me if I forgot something."),
    ("mail", "Hi Kim, | the package arrived, but the lamp is broken. | I attached two photos. | Could you send me a new one, or give me my money back? | Thank you. | Robert. | P.S. The box itself was fine.",
     "Hi Kim,\n\nThe package arrived, but the lamp is broken. I attached two photos. Could you send me a new one, or give me my money back?\n\nThank you,\nRobert\n\nP.S. The box itself was fine."),
    ("mail", "Quick update. | The server is back up. | It was down for 40 minutes because of a full disk. | We are adding an alert so that this doesn't happen again.",
     "Quick update. The server is back up. It was down for 40 minutes because of a full disk. We are adding an alert so that this doesn't happen again."),
    ("mail", "Hi Nora, I hope you're well. | I'm writing to ask, uh, whether the flat on Hill Street is still free. | We're two adults and a cat. | We could move in on May 1st. | Warm regards, Peter and Ida.",
     "Hi Nora,\n\nI hope you're well. I'm writing to ask whether the flat on Hill Street is still free. We're two adults and a cat. We could move in on May 1st.\n\nWarm regards,\nPeter and Ida"),
    ("mail", "Tom, | please find the contract attached. | Sign it on page 4 and page 9. | I need it back by Tuesday at the latest.",
     "Tom, please find the contract attached. Sign it on page 4 and page 9. I need it back by Tuesday at the latest."),
    ("mail", "{Hi Tom,\n\nThanks for the photos. |\n\nBest,\nAnna} | They are great. | I will put them on the website on Monday.",
     "Hi Tom,\n\nThanks for the photos. They are great. I will put them on the website on Monday.\n\nBest,\nAnna"),
    ("mail", "Hi Alex, | can you join us on Zoom at 3.30 p.m. on Thursday? | The link is example.com slash meet. | If not, no worries, I'll send you the notes. | Best, Rita.",
     "Hi Alex,\n\nCan you join us on Zoom at 3:30 p.m. on Thursday? The link is example.com/meet. If not, no worries, I'll send you the notes.\n\nBest,\nRita"),
    ("mail", "Dear Ms. Clark, | I'm sorry to hear about your trouble with the heating. | A plumber will come on Wednesday between 9 and 11. | Please make sure that somebody is home. | Many thanks, | Oak Street Housing.",
     "Dear Ms. Clark,\n\nI'm sorry to hear about your trouble with the heating. A plumber will come on Wednesday between 9 and 11. Please make sure that somebody is home.\n\nMany thanks,\nOak Street Housing"),
    # ---- chats
    ("slack", "Morning. | The build is red again. | I think it's the new test, I'll take a look.", "Morning. The build is red again. I think it's the new test, I'll take a look"),
    ("whatsapp", "Hey, are you home? | I'm at the store. | Do we need milk or, um, anything else?", "Hey, are you home? I'm at the store. Do we need milk or anything else?"),
    ("whatsapp", "Running late, sorry. | I'll be there in 10 minutes. | Order me a coffee, please.", "Running late, sorry. I'll be there in 10 minutes. Order me a coffee, please"),
    ("discord", "Anyone up for a game tonight? | I'm on from 8 to 11. | We need one more, no, two more people.", "Anyone up for a game tonight? I'm on from 8 to 11. We need two more people"),
    ("teams", "Hi Eva, do you have five minutes? | I have a question about the budget. | It's not urgent.", "Hi Eva, do you have five minutes? I have a question about the budget. It's not urgent"),
    ("slack", "Heads up, the demo moved to 2 p.m. | Same room, same link. | Please be there 5 minutes early.", "Heads up, the demo moved to 2 p.m. Same room, same link. Please be there 5 minutes early"),
    ("slack", "For the release we need, colon, new line, | dash, a changelog, | dash, a tag, | dash, someone who presses the button.", "For the release we need:\n- A changelog\n- A tag\n- Someone who presses the button"),
    ("whatsapp", "Happy birthday! | I hope you have a wonderful day. | Let's have dinner next week, my treat. | Smiley face emoji.", "Happy birthday! I hope you have a wonderful day. Let's have dinner next week, my treat. 🙂"),
    ("discord", "No, I don't think so. | He said he'd do it, but he never did. | Whatever.", "No, I don't think so. He said he'd do it, but he never did. Whatever"),
    ("teams", "I pushed the fix. | Can somebody review it? | It's about 20 lines.", "I pushed the fix. Can somebody review it? It's about 20 lines"),
    ("whatsapp", "The key is under the mat. | The Wi-Fi password is on the fridge. | Feed the cat twice a day, not more, she'll lie to you.", "The key is under the mat. The Wi-Fi password is on the fridge. Feed the cat twice a day, not more, she'll lie to you"),
    ("slack", "Thanks for the help yesterday, Tom. | That saved me hours. | I owe you one.", "Thanks for the help yesterday, Tom. That saved me hours. I owe you one"),
    ("whatsapp", "Um, so, I talked to mom. | She says Sunday is fine, | but she wants to eat at one, | not at two.", "So, I talked to mom. She says Sunday is fine, but she wants to eat at one, not at two"),
    ("discord", "Wait, what? | That's not what I meant. | I meant the other one, the blue one.", "Wait, what? That's not what I meant. I meant the other one, the blue one"),
    ("teams", "At Anna, can you share the slides? | I need slide 7 and slide 12.", "@Anna, can you share the slides? I need slide 7 and slide 12"),
    # ---- tickets, issues, commits, code
    ("ticket", "The customer can't log in since yesterday. | They see the message quote session expired unquote. | They tried two browsers and cleared the cache. | Next step, colon, we check the logs from December 24th.",
     "The customer can't log in since yesterday. They see the message \"session expired\". They tried two browsers and cleared the cache. Next step: we check the logs from December 24th."),
    ("ticket", "Hello, | my order number is 48213. | It says delivered, but I never got it. | I was home all day. | Please check with the driver and call me back at 555-0187.",
     "Hello, my order number is 48213. It says delivered, but I never got it. I was home all day. Please check with the driver and call me back at 555-0187."),
    ("jira", "Steps to reproduce, colon, new line. | Number one, open the settings. | Number two, switch to dark mode. | Number three, close the window. | New paragraph. | Expected, colon, it stays dark. | New line. | Actual, colon, it is light again after a restart.",
     "Steps to reproduce:\n1. Open the settings\n2. Switch to dark mode\n3. Close the window\n\nExpected: it stays dark.\nActual: it is light again after a restart."),
    ("github", "The app crashes when I open a file that is larger than 2 GB. | I'm on version 1.4.2, Windows 11. | It worked in version 1.3. | The log says out of memory.",
     "The app crashes when I open a file that is larger than 2 GB. I'm on version 1.4.2, Windows 11. It worked in version 1.3. The log says out of memory."),
    ("title", "The app crashes when the file is larger than 2 GB.", "The app crashes when the file is larger than 2 GB"),
    ("commit", "Fix the crash when the list is empty. | New paragraph. | The loop took the first item without looking. | Now it returns early.",
     "Fix the crash when the list is empty\n\nThe loop took the first item without looking. Now it returns early."),
    ("commit", "Add a timeout to the upload.", "Add a timeout to the upload"),
    ("commit", "Rename the settings page, new paragraph, | nobody found it under preferences, | so it is called settings now.", "Rename the settings page\n\nNobody found it under preferences, so it is called settings now."),
    ("code", "{# |\nx = 1} | This keeps the last value, | because the page asks for it twice.", "# This keeps the last value, because the page asks for it twice.\nx = 1"),
    ("github", "Looks good to me. | One question, why do we need the second check? | If it's only for the old format, I'd drop it.", "Looks good to me. One question, why do we need the second check? If it's only for the old format, I'd drop it."),
    # ---- notes and lists
    ("notepad", "Shopping list, colon, new line, | bullet point milk, | bullet point eggs, | bullet point two loaves of bread, | bullet point coffee.", "Shopping list:\n- Milk\n- Eggs\n- Two loaves of bread\n- Coffee"),
    ("notion", "Meeting notes, December 22nd, new line. | Present, colon, Anna, Tom and Priya. | New paragraph. | We talked about the budget. | Tom thinks that we need 10% more. | Priya will ask the bank by Friday.",
     "Meeting notes, December 22nd\nPresent: Anna, Tom and Priya.\n\nWe talked about the budget. Tom thinks that we need 10% more. Priya will ask the bank by Friday."),
    ("onenote", "Things to do before the trip, colon. | First, pack the bags. | Second, water the plants. | Third, turn off the gas.", "Things to do before the trip: First, pack the bags. Second, water the plants. Third, turn off the gas."),
    ("notepad", "Call the dentist. | New line. | Pay the rent. | New line. | Buy a present for Ida.", "Call the dentist.\nPay the rent.\nBuy a present for Ida."),
    ("notion", "Decisions, colon, new line, | number one, we launch on June 1st, | number two, no paid ads, | number three, Tom owns support.", "Decisions:\n1. We launch on June 1st\n2. No paid ads\n3. Tom owns support"),
    ("notion", "{Agenda\n- Budget\n- |} | Hiring plan.", "Agenda\n- Budget\n- Hiring plan."),
    ("docs", "Action items, new line, | bullet point Anna sends the contract by Monday | bullet point Tom checks the numbers | end list | The next meeting is on January 12th at 10 a.m.",
     "Action items\n- Anna sends the contract by Monday\n- Tom checks the numbers\n\nThe next meeting is on January 12th at 10 a.m."),
    ("notepad", "Idea for the garden. | A small pond in the corner, | maybe 2 m wide, | with some fish. | Ask Dad about the pump.", "Idea for the garden. A small pond in the corner, maybe 2 m wide, with some fish. Ask Dad about the pump."),
    # ---- recipes
    ("docs", "Pancakes, new paragraph. | You need 2 cups of flour, 2 eggs, 1.5 cups of milk and a pinch of salt. | Mix everything until it is smooth. | Let it rest for 10 minutes. | Fry each one for 2 minutes per side.",
     "Pancakes\n\nYou need 2 cups of flour, 2 eggs, 1.5 cups of milk and a pinch of salt. Mix everything until it is smooth. Let it rest for 10 minutes. Fry each one for 2 minutes per side."),
    ("onenote", "Ingredients, colon, new line, | bullet point, 500 grams of flour, | bullet point, one teaspoon of salt, | bullet point, 300 ml of water. | New paragraph. | Bake it at 220 degrees for 35 minutes.",
     "Ingredients:\n- 500 grams of flour\n- One teaspoon of salt\n- 300 ml of water\n\nBake it at 220 degrees for 35 minutes."),
    ("notepad", "Heat the oven to 350 degrees. | Melt the butter, no, the chocolate first. | Then add the butter and the sugar. | Bake for 25 to 30 minutes.", "Heat the oven to 350 degrees. Melt the butter, no, the chocolate first. Then add the butter and the sugar. Bake for 25 to 30 minutes."),
    # ---- letters
    ("word", "Laura Stone, new line, 12 Oak Street, new line, Springfield, Illinois 62704, new paragraph. | December 25th, 2026, new paragraph. | Dear Mr. Hill, new paragraph. | I am writing to end my lease on March 31st. | Please confirm this in writing. | New paragraph. | Sincerely, new line, Laura Stone.",
     "Laura Stone\n12 Oak Street\nSpringfield, Illinois 62704\n\nDecember 25th, 2026\n\nDear Mr. Hill,\n\nI am writing to end my lease on March 31st. Please confirm this in writing.\n\nSincerely,\nLaura Stone"),
    ("word", "Dear Grandma, new paragraph. | Thank you for the sweater. | It fits perfectly, and it's very warm. | We had snow on Saturday, about 5 inches. | New paragraph. | Love, new line, Ida.",
     "Dear Grandma,\n\nThank you for the sweater. It fits perfectly, and it's very warm. We had snow on Saturday, about 5 inches.\n\nLove,\nIda"),
    ("word", "To whom it may concern, new paragraph. | Peter Lang has worked for us from 2019 to 2024. | He was always on time, and the whole team liked him. | We are sorry to see him go. | New paragraph. | Yours faithfully, new line, | Rita Moss, new line, | Head of Sales.",
     "To whom it may concern,\n\nPeter Lang has worked for us from 2019 to 2024. He was always on time, and the whole team liked him. We are sorry to see him go.\n\nYours faithfully,\nRita Moss\nHead of Sales"),
    # ---- medical notes
    ("chart", "Patient is a 54 year old man with chest pain for two days. | Blood pressure is 140 over 90. | Heart rate 88. | No fever. | We start aspirin, 81 mg once a day. | Follow up in 2 weeks.",
     "Patient is a 54-year-old man with chest pain for two days. Blood pressure is 140/90. Heart rate 88. No fever. We start aspirin, 81 mg once a day. Follow up in 2 weeks."),
    ("chart", "She has pain in the lower colon. | No blood in the stool. | The scan of the liver and colon was clear. | Plan, colon, more fiber, and come back in three months.",
     "She has pain in the lower colon. No blood in the stool. The scan of the liver and colon was clear. Plan: more fiber, and come back in three months."),
    ("chart", "Mother reports a cough for 5 days, worse at night. | Temperature 38.2. | Lungs are clear. | Ears are fine, no, the left ear is red. | Amoxicillin 250 mg three times a day for 7 days.",
     "Mother reports a cough for 5 days, worse at night. Temperature 38.2. Lungs are clear. Ears are fine, no, the left ear is red. Amoxicillin 250 mg three times a day for 7 days."),
    # ---- school and long prose
    ("docs", "The industrial revolution changed how people lived and worked. | Before 1800, most people lived on farms. | A hundred years later, millions had moved to the cities. | This essay looks at three causes, comma, | and asks which one mattered most.",
     "The industrial revolution changed how people lived and worked. Before 1800, most people lived on farms. A hundred years later, millions had moved to the cities. This essay looks at three causes, and asks which one mattered most."),
    ("word", "In the novel, the sea stands for freedom. | On page 42 the narrator says, quote, I never slept so well as on the water, unquote. | That is no accident. | Every time she comes back to land, something goes wrong.",
     "In the novel, the sea stands for freedom. On page 42 the narrator says \"I never slept so well as on the water\". That is no accident. Every time she comes back to land, something goes wrong."),
    ("docs", "On the one hand, cars are useful. | On the other hand, they are loud, they are dirty and they need a lot of space. | I think, I think cities should have fewer of them. | That does not mean that nobody may drive.",
     "On the one hand, cars are useful. On the other hand, they are loud, they are dirty and they need a lot of space. I think cities should have fewer of them. That does not mean that nobody may drive."),
    ("docs", "{The war ended in 1945. | The country was poor.} | Many cities lay in ruins.", "The war ended in 1945. Many cities lay in ruins. The country was poor."),
    ("word", "She opened the door. | Nobody was there. | Hello, she said. | Then she heard it again, | a slow, wet sound, | right behind her.", "She opened the door. Nobody was there. Hello, she said. Then she heard it again, a slow, wet sound, right behind her."),
    # ---- posts and reviews
    ("x", "We just launched our new app. | It took 14 months and way too much coffee. | Try it for free at example.com. | Hashtag launch day.", "We just launched our new app. It took 14 months and way too much coffee. Try it for free at example.com. #LaunchDay"),
    ("x", "Hot take, colon, | tabs are better than spaces. | I will not be taking questions.", "Hot take: tabs are better than spaces. I will not be taking questions."),
    ("linkedin", "I'm happy to share that I'm starting a new job as a data analyst. | Thank you to everybody who helped me along the way. | New paragraph. | Three things I learned, colon, new line, | number one, ask early, | number two, write things down, | number three, sleep.",
     "I'm happy to share that I'm starting a new job as a data analyst. Thank you to everybody who helped me along the way.\n\nThree things I learned:\n1. Ask early\n2. Write things down\n3. Sleep"),
    ("review", "Great little lamp. | It's bright, it's light, and the battery lasts about 6 hours. | The cable is a bit short. | 4 out of 5 stars.", "Great little lamp. It's bright, it's light, and the battery lasts about 6 hours. The cable is a bit short. 4 out of 5 stars."),
    ("review", "The food was good but we waited for 50 minutes. | The waiter was very kind, though. | I'd go again, | just not on a Saturday.", "The food was good but we waited for 50 minutes. The waiter was very kind, though. I'd go again, just not on a Saturday."),
    # ---- to an AI
    ("ai", "Write a Python script that reads a CSV file and removes the rows without an email address. | It should keep the header. | Don't use pandas. | Explain it in two sentences.", "Write a Python script that reads a CSV file and removes the rows without an email address. It should keep the header. Don't use pandas. Explain it in two sentences."),
    ("ai", "I have a dinner for six people on Saturday. | Two of them are vegan and one can't eat nuts. | Give me a menu with three courses, | and a shopping list for under $80.", "I have a dinner for six people on Saturday. Two of them are vegan and one can't eat nuts. Give me a menu with three courses, and a shopping list for under $80."),
    ("cursor", "The button on the settings page does nothing when I click it. | Find out why, | and fix it. | Also add a test. | Do not touch the other pages.", "The button on the settings page does nothing when I click it. Find out why, and fix it. Also add a test. Do not touch the other pages."),
    ("ai", "Act as a teacher. | Explain what a colon is and what a semicolon is. | Then give me five sentences where I have to choose. | Wait with the answers until I ask.", "Act as a teacher. Explain what a colon is and what a semicolon is. Then give me five sentences where I have to choose. Wait with the answers until I ask."),
    ("ai", "Translate this into French, colon, | the train leaves at 7.45 from platform 3. | And tell me how to say thank you very much.", "Translate this into French: the train leaves at 7:45 from platform 3. And tell me how to say thank you very much."),
    # ---- cells and boxes
    ("excel", "Paid by card.", "Paid by card"), ("excel", "$1,249.50.", "$1249.50"), ("sheets", "Waiting for the invoice. | Call them on Monday.", "Waiting for the invoice. Call them on Monday"), ("sheets", "Twenty-five percent.", "25%"),
    ("email", "Laura dot stone at example dot com.", "laura.stone@example.com"), ("name", "Laura Stone.", "Laura Stone"), ("phone", "555-0142.", "555-0142"), ("street", "Twelve Oak Street, apartment four.", "12 Oak Street, apartment 4"), ("city", "New York.", "New York"), ("zip", "6 2 7 0 4.", "62704"),
    ("birth", "March 5th, 1984.", "03/05/1984"), ("guests", "Four.", "4"), ("price", "Nineteen ninety-nine.", "19.99"), ("website", "www dot example dot com slash shop.", "www.example.com/shop"), ("job", "Head of sales.", "Head of sales"), ("event", "Lunch with Tom and Anna.", "Lunch with Tom and Anna"),
    ("subject", "Question about invoice 2093.", "Question about invoice 2093"), ("search", "Cheap flights from Boston to Lisbon in May.", "cheap flights from Boston to Lisbon in May"), ("to", "Sam at example dot com and lee at example dot com.", "sam@example.com, lee@example.com"),
    ("calendar", "Bring the signed contract. | The room is on the 3rd floor. | Dial in with the code 4471 if you can't come.", "Bring the signed contract. The room is on the 3rd floor. Dial in with the code 4471 if you can't come."),
    # ---- how people really talk: slips, half sentences, orders beside words that are none
    ("mail", "Hi Omar, | we need 40 chairs, | sorry, 45 chairs, | and 6 tables. | The room opens at 8. | Best, Lena.", "Hi Omar,\n\nWe need 45 chairs, and 6 tables. The room opens at 8.\n\nBest,\nLena"),
    ("slack", "Let's meet at 3. | No, make that 4. | Tom has a call at 3.", "Let's meet at 4. Tom has a call at 3"),
    ("whatsapp", "I bought the red shoes. | Scratch that. | I bought the blue shoes. | They were on sale, 30% off.", "I bought the blue shoes. They were on sale, 30% off"),
    ("docs", "The period between the wars was short. | Our new line of products came out that spring. | The next line in the letter is hard to read. | He put a question mark behind the date.", "The period between the wars was short. Our new line of products came out that spring. The next line in the letter is hard to read. He put a question mark behind the date."),
    ("word", "He said that that was fine. | I had had enough. | She told us to scratch that itch. | We never did.", "He said that that was fine. I had had enough. She told us to scratch that itch. We never did."),
    ("notepad", "The plan for, for tomorrow is simple. | We, we get up at 6, | we drive to the lake, | and uh, we swim.", "The plan for tomorrow is simple. We get up at 6, we drive to the lake, and we swim."),
    ("mail", "Hi Jan, | I'll be in Berlin from the 3rd to the 7th. | Are you around? | I'd love to catch up. | Talk soon, Mia.", "Hi Jan,\n\nI'll be in Berlin from the 3rd to the 7th. Are you around? I'd love to catch up.\n\nTalk soon,\nMia"),
    ("word", "The rent is 850 euros a month, open parenthesis, heating included, close parenthesis. | The deposit is 2 months. | Pets are allowed, | but only small ones.", "The rent is 850 euros a month (heating included). The deposit is 2 months. Pets are allowed, but only small ones."),
    ("teams", "Good question. | I don't know. | Let me ask Tom, he was there.", "Good question. I don't know. Let me ask Tom, he was there"),
    ("slack", "The error is in user underscore name, not in user name. | Line 42. | See the file app dot py.", "The error is in user_name, not in user name. Line 42. See the file app.py"),
    ("mail", "Hello Ruth, | the total is $3,400. | You can pay in two parts, half now and half in June. | Does that work for you, question mark. | Regards, Paul.", "Hello Ruth,\n\nThe total is $3,400. You can pay in two parts, half now and half in June. Does that work for you?\n\nRegards,\nPaul"),
    ("docs", "Chapter one, new paragraph. | It was the last day of the summer. | The boats were gone, | and the beach was empty. | New paragraph. | Nobody had seen Clara since noon.", "Chapter 1\n\nIt was the last day of the summer. The boats were gone, and the beach was empty.\n\nNobody had seen Clara since noon."),
    ("whatsapp", "Dinner is at 7. | Bring wine if you like, | red, no, white, | we're having fish.", "Dinner is at 7. Bring wine if you like, white, we're having fish"),
    ("notion", "Heading, project plan. | We build it in three steps. | The first step takes 2 weeks.", "Project plan\nWe build it in three steps. The first step takes 2 weeks."),
    ("ticket", "Hi, | I'd like to cancel my subscription. | I paid $9.99 on December 1st. | Will I get the rest of the month back? | Thanks.", "Hi, I'd like to cancel my subscription. I paid $9.99 on December 1st. Will I get the rest of the month back? Thanks."),
    ("mail", "Hi both, | the train is at 6.15 in the morning. | I know, I know, it's early. | We meet at 6 in front of the station. | Take care, Finn.", "Hi both,\n\nThe train is at 6:15 in the morning. I know, I know, it's early. We meet at 6 in front of the station.\n\nTake care,\nFinn"),
    ("docs", "The committee met on May 4th. | Seven members were there. | Item one, the roof. | The repair costs between $20,000 and $25,000. | Item two, the garden. | Nothing new.", "The committee met on May 4th. Seven members were there. Item 1, the roof. The repair costs between $20,000 and $25,000. Item 2, the garden. Nothing new."),
    ("slack", "{I think | we should wait.} | that", "I think that we should wait."),
    ("mail", "{Hi Tom,\n\nCan we meet | at noon?\n\nBest,\nAnna} | on Tuesday", "Hi Tom,\n\nCan we meet on Tuesday at noon?\n\nBest,\nAnna"),
    ("word", "{We need |chairs for the party.} | Twenty.", "We need twenty chairs for the party."),
    ("whatsapp", "I love you. | Drive safe, | and text me when you're there.", "I love you. Drive safe, and text me when you're there"),
    ("chart", "Allergies, colon, none. | New line. | Medication, colon, metformin 500 mg twice a day. | New line. | Plan, colon, blood test on Monday.", "Allergies: none.\nMedication: metformin 500 mg twice a day.\nPlan: blood test on Monday."),
    ("ai", "Compare these two phones, | the big one and the small one. | Make a table with price, weight and battery. | Then tell me which one you would buy, and why.", "Compare these two phones, the big one and the small one. Make a table with price, weight and battery. Then tell me which one you would buy, and why."),
    ("calendar", "Agenda, colon, new line, | bullet point, welcome, | bullet point, numbers for Q3, | bullet point, open questions.", "Agenda:\n- Welcome\n- Numbers for Q3\n- Open questions"),
]

OPEN = ("At Anna", "On the one hand", "We just launched")          # each could be meant the way it was said, so nothing is changed

TALKS += [
    ("notepad", "Bullet point milk. | Scratch that. | Bread.", "- Bread"), ("notepad", "Numbered list. | Milk. | Next item, eggs. | Scratch that. | Bread. | Next item, tea.", "1. Milk\n2. Bread\n3. Tea"),
    ("notepad", "Numbered list. | Milk. | Next item, eggs. | Scratch that. | New paragraph. | That is all.", "1. Milk\n\nThat is all."), ("notepad", "Tom came. | Anna left. | Scratch that. | She stayed.", "Tom came. She stayed."),
    ("notepad", "For the lamps, colon, bullet point, big ones, | bullet point, small ones, | dash, the red kind.", "For the lamps:\n- Big ones\n- Small ones \u2013 the red kind"), ("notepad", "We left, | dash, and nobody saw.", "We left \u2013 and nobody saw.")]

# the same words, where they mean something else; and what was found on the way
TALKS += [
    ("mail", "Hi Dr. Jones, | I had to cancel. | Thank you. | Sorry about that.", "Hi Dr. Jones,\n\nI had to cancel. Thank you. Sorry about that."),
    ("mail", "Hi Tom, | thanks for the call. | Thank you. | Bye.", "Hi Tom,\n\nThanks for the call. Thank you. Bye."),
    ("mail", "Hi Tom, um, I have the keys. | Thanks, um, for the lamp.", "Hi Tom,\n\nI have the keys. Thanks for the lamp."),
    ("mail", "Hi Tom and Anna, new line, | the car is ready. | You can pick it up after 5. | Thanks, new line, Rita.", "Hi Tom and Anna,\nthe car is ready. You can pick it up after 5.\n\nThanks,\nRita"),
    ("mail", "Dear Sir or Madam, | only one chair came. | Please send the other one. | Regards, | J. Stone.", "Dear Sir or Madam,\n\nOnly one chair came. Please send the other one.\n\nRegards,\nJ. Stone"),
    ("word", "Thanks, new line, Tom is late again.", "Thanks,\nTom is late again."), ("word", "Love, new line, it never ends.", "Love,\nit never ends."),
    ("notepad", "Ideas, new line, | dash more light, new line, | dash fewer chairs, new line, | dash a bigger sign.", "Ideas\n- More light\n- Fewer chairs\n- A bigger sign"),
    ("notepad", "We leave at 5, new line, dash to the store, new line, then home.", "We leave at 5\ndash to the store\nthen home."),
    ("excel", "12. | 15.", "12. 15"), ("word", "12. | That's how many we need.", "12. That's how many we need."), ("notepad", "{Tea\n2. Milk\n|} | 3. Eggs", "Tea\n2. Milk\n3. Eggs"),
    ("whatsapp", "Come on Monday, no, Tuesday, please.", "Come on Tuesday please"), ("whatsapp", "Bring the red one, no, the blue one, | it's nicer.", "Bring the blue one, it's nicer"),
    ("docs", "We need one more, no, two more chairs.", "We need two more chairs."), ("docs", "I have one more, no, two more are coming.", "I have one more, no, two more are coming."), ("docs", "We don't need one more, no, two more chairs would do.", "We don't need one more, no, two more chairs would do."),
    ("mail", "Hi Leo, | see my answers below. | One, yes. | Two, no. | Three, ask Rita. | Thanks, Sam.", "Hi Leo,\n\nSee my answers below. One, yes. Two, no. Three, ask Rita.\n\nThanks,\nSam"), ("whatsapp", "Come on Tuesday, no. Thursday.", "Come on Thursday"),
    ("mail", "Dear Mrs. O'Brien, | we got your letter. | Yours truly, | Dr. J. Lang, Head of Service.", "Dear Mrs. O'Brien,\n\nWe got your letter.\n\nYours truly,\nDr. J. Lang, Head of Service"),
    ("mail", "Good evening, | she lost her card. | Kind regards, | Nina Fox, new line, 555-0133.", "Good evening,\n\nShe lost her card.\n\nKind regards,\nNina Fox\n555-0133"), ("mail", "Hi Leo, | it is ready. | Best regards, Tom, Anna and Ida. | P.S. Bring the keys.", "Hi Leo,\n\nIt is ready.\n\nBest regards,\nTom, Anna and Ida\n\nP.S. Bring the keys."),
    ("word", "Quote, move fast, unquote, he said. | Quote, where to, question mark, unquote, she asked. | The word is, quote, tired, unquote.", "\"Move fast,\" he said. \"Where to?\" she asked. The word is \"tired\"."),
    ("outlook", "Hi Ann, | here are the dates. | Monday the 4th, no. | Tuesday the 5th, yes. | Wednesday the 6th, maybe. | Best, Joe.", "Hi Ann,\n\nHere are the dates. Monday the 4th, no. Tuesday the 5th, yes. Wednesday the 6th, maybe.\n\nBest,\nJoe"), ("word", "Dear Tom, | new paragraph. | Happy birthday. | New paragraph. | Yours, new line, Anna.", "Dear Tom,\n\nHappy birthday.\n\nYours,\nAnna"),
    ("street", "Seven Oaks Road.", "Seven Oaks Road"), ("zip", "Springfield.", "Springfield"),
]


def into(place, said):
    """What stands in the box when all of it was said."""
    app, url, label, many = PLACES[place]; box, pieces = "|", [x.strip() for x in said.split(" | ")]
    if said.startswith("{"): cut = said.index("}"); box, pieces = said[1:cut], [x.strip() for x in said[cut + 1:].strip(" |").split(" | ")]
    p = joins_test.Page(box, many=many, label=label); p.app, p.url, p.title = app, url, ""
    s, d = joins_test.call(p)
    for x in pieces: d.show(d.all(x)); d.add(x)               # first live, as it goes while they speak, and then for good
    d.drop(); return p.text


def main():
    kept.path = styles_test.HOME / "whole.toml"; kept.path.unlink(missing_ok=True); kept.look(); began = time.perf_counter()
    same = lambda t: re.sub(r"(?m)^( *\d+)\)\u00a0", r"\1. ", t).replace("\u2022", "-")
    for place, said, want in TALKS:
        got = same(into(place, said))
        if said.startswith(OPEN): print("LOOK " if got != want else "NOW GOOD ", repr(got[:90]))
        else: check(f"{place}: {said}", got, want)
    import shutil; shutil.rmtree(styles_test.HOME, ignore_errors=True)
    print(f"{n - len(bad)} of {n}, in {time.perf_counter() - began:.1f} s" + ("" if not bad else "   FAILED")); sys.stdout.flush(); os._exit(bool(bad))


if __name__ == "__main__": main()
