"""Every sentence here is one way to say a piece of code, and what has to come out. Then the add-on itself, with a pretend window: nothing is typed anywhere real.

It does not prove how an editor takes the text: some close brackets and indent lines by themselves."""
import re
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

a, host = load(__file__)
spoken, bad, n = a.module.spoken, 0, 0


def check(ok, what, more=""):
    global bad, n
    n, bad = n + 1, bad + (not ok)
    if not ok:
        print("FAIL", what, more)


# language|what he says|what has to come out. \n is a new line there, and with <raw> it is these two letters. \| is a |
TABLE = r'''
# names: the way of writing is said
|camel case user name|userName
|Camel case user name.|userName
|camelcase user name|userName
|camel-case get HTTP response|getHttpResponse
|camel case get u r l|getUrl
|camel case user i d|userId
|camel case user two|user2
|camel case step twenty five|step25
|camel case two factor|twoFactor
|camel case 2 factor code|twoFactorCode
|camel case is active|isActive
|camel case for each item|forEachItem
|camel case wait for user and retry|waitForUserAndRetry
|camel case hash map|hashMap
|camel case dash board|dashBoard
|camel case star rating|starRating
|camel case percent complete|percentComplete
|camel case dot product|dotProduct
|camel case equals ignore case|equalsIgnoreCase
|camel case string builder|stringBuilder
|camel case capital k means|KMeans
|camel case user name equals five|userName = 5
|camel case count minus one|count - 1
|camel case get user open close paren|getUser()
|camel case userName|userName
|camo case user name|userName
|pascal case user service|UserService
|pass call case user service|UserService
|upper camel case user service|UserService
|snake case user name|user_name
|snake case userName|user_name
|snake case user name two|user_name_2
|snake case x one|x1
|snake case tab index|tab_index
|snake case number of items in list|number_of_items_in_list
|kebab case my component|my-component
|kebob case main nav bar|main-nav-bar
|constant case max retry count|MAX_RETRY_COUNT
|screaming snake case max size|MAX_SIZE
|screaming case max size|MAX_SIZE
|upper snake case api key|API_KEY
|dot case app user name|app.user.name
|path case src main app|src/main/app
|flat case user name|username
|no spaces user name|username
|title case user guide|User Guide
|snake|snake
|camel user id dot to string open close paren|userId.toString()
|camel user id dot to string open and close parens|userId.toString()
|pascal user service dot get user open paren close paren|UserService.get_user()
js|pascal user service dot get user open paren close paren|UserService.getUser()
cs|pascal user service dot get user open paren close paren|UserService.GetUser()
|constant max size equals ten|MAX_SIZE = 10
# spelling
|spell alpha bravo|ab
|spell a b c|abc
|spell capital k eight s|K8s
|capital k|K
|capital kilo|K
|spell x ray yankee|xy
|spell u r l equals one|url = 1
|x equals spell a b two|x = ab2
# single marks
|arrow|->
js|arrow|=>
go|arrow|<-
|fat arrow|=>
|thin arrow|->
|double equals|==
|triple equals|===
|not equal|!=
|not equals|!=
js|x not equal y|x !== y
js|x bang equals y|x != y
sql|a not equal b|a <> b
|plus equals|+=
|dash dash|--
|dash|-
|hash|#
|pipe|\|
|double pipe|\|\|
|double ampersand|&&
|back tick|`
|backtick|`
|underscore|_
|new line|\n
|open bracket|[
|close curly brace|}
|open angle bracket|<
|semi colon|;
|colon equals|:=
|dot dot dot|...
|star|*
|percent|%
|at sign|@
|tilde|~
|backslash n|\n <raw>
|open close brackets|[]
|empty parens|()
|empty string|""
# underscore and dunder
|underscore init|_init
|double underscore init|__init
|underscore user name|_user_name
|dunder init|__init__
|dunder get item|__getitem__
python|def dunder init dunder open paren self close paren colon|def __init__(self):
python|x equals point five|x = 0.5
python|return point two five|return 0.25
css|margin dash top colon ten px semicolon|margin-top: 10px;
css|background dash color colon red semicolon|background-color: red;
css|padding hyphen left|padding-left
css|width colon one hundred percent semicolon|width: 100%;
css|margin colon zero auto|margin: 0 auto
|x underscore y|x_y
python|for underscore in range open paren ten close paren colon|for _ in range(10):
python|if dunder name double equals string dunder main end string colon|if __name__ == "__main__":
python|def dunder init open paren self comma name close paren colon|def __init__(self, name):
# python lines
|x equals open bracket one comma two close bracket|x = [1, 2]
|X equals open bracket 1, comma 2 close bracket.|x = [1, 2]
|if user dot is active and count greater than or equal to ten colon|if user.is_active and count >= 10:
python|if user dot is active and count greater than or equal to ten colon|if user.is_active and count >= 10:
python|if x equals five colon|if x == 5:
python|if x is none colon|if x is None:
python|if x is not none colon|if x is not None:
python|if not user dot is admin colon|if not user.is_admin:
python|if name not in names colon|if name not in names:
python|else colon|else:
python|else if x less than three colon|elif x < 3:
python|while true colon|while True:
python|for i in range open paren len open paren items close paren close paren colon|for i in range(len(items)):
python|def get user open paren user id comma limit equals ten close paren colon|def get_user(user_id, limit=10):
python|def load open close paren arrow none colon|def load() -> None:
python|return user name|return user_name
python|return code equals five|return_code = 5
python|return minus one|return -1
python|return x minus one|return x - 1
python|class user service colon|class UserService:
python|class user service open paren base model close paren colon|class UserService(BaseModel):
python|raise value error open paren string bad input end string close paren|raise ValueError("bad input")
python|except key error as e colon|except KeyError as e:
python|import numpy as np|import numpy as np
python|from collections import default dict|from collections import defaultdict
python|from dot import views|from . import views
python|self dot user name equals user name|self.user_name = user_name
python|items dot append open paren x close paren|items.append(x)
python|x equals items open bracket zero close bracket|x = items[0]
python|x equals items open bracket one colon three close bracket|x = items[1:3]
python|d equals open brace string a end string colon one close brace|d = {"a": 1}
python|x equals y if y else zero|x = y if y else 0
python|open bracket x for x in items if x greater than two close bracket|[x for x in items if x > 2]
python|total plus equals price times two|total += price * 2
python|star args comma star star kwargs|*args, **kwargs
python|x equals two star star eight|x = 2 ** 8
python|at property|@property
python|at sign static method|@staticmethod
python|is instance open paren x comma int close paren|isinstance(x, int)
python|with open open paren path close paren as f colon|with open(path) as f:
python|with open paren|with (
python|print open paren f string hello open brace name close brace end string close paren|print(f"hello {name}")
python|lambda x colon x plus one|lambda x: x + 1
python|await fetch open close paren|await fetch()
python|x equals true|x = True
python|deaf get user open close paren colon|def get_user():
python|x colon int equals five|x: int = 5
# numbers and words that sound like them
|x equals for|x = 4
|x equals four|x = 4
|x equals to|x = 2
|for x in items colon|for x in items:
python|wait for user open close paren|wait_for_user()
|x equals forty two|x = 42
|x equals one hundred and five|x = 105
|x equals two thousand twenty six|x = 2026
|x equals four two|x = 42
|x equals three point one four|x = 3.14
|x equals 3.14|x = 3.14
|port equals 8080|port = 8080
|x equals 1,000|x = 1000
|x equals negative five|x = -5
|x equals minus five|x = -5
|x equals zero x f f|x = 0xff
|x one equals y two|x1 = y2
# words that are marks elsewhere
|hash map equals open close brace|hash_map = {}
|star rating|*rating
js|star rating equals five|starRating = 5
|percent complete equals ten|percent_complete = 10
|obj dot hash open close paren|obj.hash()
|obj dot minus open paren one close paren|obj.minus(1)
python|comment use a dash here, for safety|# use a dash here, for safety
python|comment to do fix the login|# TODO fix the login
python|hash check this for equals|# check this for equals
js|comment open the door|// open the door
js|slash slash wait a minute|// wait a minute
sql|dash dash all users|-- all users
|comment equals x|comment = x
# strings
|string hello world end string|"hello world"
|string Hello World end string|"Hello World"
|quote hello quote|"hello"
|open quote hello there close quote|"hello there"
|single quote a single quote|'a'
|string hello comma world end string|"hello, world"
|string press dash to go on end string|"press dash to go on"
|string this equals that for two people end string|"this equals that for two people"
|string wait exclamation mark end string|"wait!"
|string slash api slash users end string|"/api/users"
|string index.html end string|"index.html"
|string well-known end string|"well-known"
|string snake case user id end string|"user_id"
|string hello and string|"hello"
sql|string it's end string|'it''s'
js|name colon string|name: string
ts|const user name colon string equals string sam end string semicolon|const userName: string = "sam";
|backtick hello backtick|`hello`
js|backtick hi dollar open brace name close brace backtick|`hi ${name}`
|x dot to string open close paren|x.to_string()
# javascript, typescript
js|const user name equals await get user open paren id close paren semicolon|const userName = await getUser(id);
js|if open paren x equals five close paren open brace|if (x === 5) {
js|if open paren user and not done close paren open brace|if (user && !done) {
js|close brace else open brace|} else {
js|function get user open paren id close paren open brace|function getUser(id) {
js|const f equals open paren x close paren arrow x plus one|const f = (x) => x + 1
js|let x equals open brace a colon one comma b colon two close brace|let x = { a: 1, b: 2 }
js|const open brace a comma b close brace equals props|const { a, b } = props
js|for open paren const item of items close paren open brace|for (const item of items) {
js|for open paren let i equals zero semicolon i less than ten semicolon i plus plus close paren open brace|for (let i = 0; i < 10; i++) {
js|import react from string react end string|import react from "react"
js|x equals a question mark one colon two|x = a ? 1 : 2
js|user question mark dot name|user?.name
js|a double question mark b|a ?? b
js|spread props|...props
js|console dot log open paren user name close paren|console.log(userName)
js|json dot stringify open paren data close paren|JSON.stringify(data)
js|throw new error open paren string no end string close paren|throw new Error("no")
js|class app extends component open brace|class App extends Component {
js|if open paren x is null close paren|if (x === null)
js|module dot exports equals app|module.exports = app
ts|interface user props open brace|interface UserProps {
ts|name question mark colon string|name?: string
ts|type user id equals string pipe number|type UserId = string \| number
ts|items colon array open angle string close angle|items: array<string>
# others
cs|public string name open brace get semicolon set semicolon close brace|public string name { get; set; }
cs|var user list equals new user list open close paren semicolon|var userList = new UserList();
cs|x dot to string open close paren semicolon|x.ToString();
go|if err not equal nil open brace|if err != nil {
go|x comma err colon equals load open close paren|x, err := load()
go|func main open close paren open brace|func main() {
rust|let mut user count equals zero semicolon|let mut user_count = 0;
rust|fn main open close paren open brace|fn main() {
rust|let x equals load open close paren question mark semicolon|let x = load()?;
rust|for i in zero dot dot ten open brace|for i in 0..10 {
rust|impl display for user open brace|impl Display for User {
rust|std double colon fs|std::fs
c|hash include|#include
c|node arrow next|node->next
sql|select star from users where id equals five|SELECT * FROM users WHERE id = 5
sql|select user name comma count open paren star close paren from orders group by user name|SELECT user_name, count(*) FROM orders GROUP BY user_name
sql|select name from users where email is not null order by name limit ten|SELECT name FROM users WHERE email IS NOT NULL ORDER BY name LIMIT 10
sql|insert into users open paren name close paren values open paren string sam end string close paren|INSERT INTO users (name) VALUES ('sam')
# a terminal
shell|get status|git status
shell|git commit dash m string first try end string|git commit -m "first try"
shell|ls dash l a|ls -la
shell|ls dash l a pipe grep foo|ls -la \| grep foo
shell|npm install dash dash save dash dev|npm install --save-dev
shell|git log dash dash oneline dash n five|git log --oneline -n 5
shell|cd dot dot slash source|cd ../source
shell|cd slash etc|cd /etc
shell|cat src slash main dot py|cat src/main.py
shell|git add dot|git add .
shell|dot slash install dot sh|./install.sh
shell|echo dollar home|echo $HOME
shell|python main.py|python main.py
shell|npm run build double ampersand npm test|npm run build && npm test
shell|git checkout dash b kebab case fix login|git checkout -b fix-login
shell|grep dash capital r foo dot|grep -R foo .
shell|git push origin main|git push origin main
shell|export x equals five|export x=5
shell|cd tilde slash code|cd ~/code
shell|echo hello greater than out dot txt|echo hello > out.txt
# lines
python|x equals one new line y equals two|x = 1\ny = 2
python|if xs colon new line indent return y|if xs:\n    return y
js|if open paren x close paren open brace new line indent return semicolon new line close brace|if (x) {\n  return;\n}
|indent equals four|indent = 4
|indent x|    x
# more
python|not found equals true|not_found = True
js|not found equals true|notFound = true
js|return not found|return !found
js|x equals not user dot is active|x = !user.isActive
python|user dot sign in open close paren|user.sign_in()
python|if user dot is logged in colon|if user.is_logged_in:
python|x equals y or z|x = y or z
python|assert x equals y|assert x == y
python|print open paren string total colon end string comma total close paren|print("total:", total)
python|x equals string end string|x = ""
python|print open paren x comma y close paren|print(x, y)
python|x equals f open paren a equals one comma b equals two close paren|x = f(a=1, b=2)
python|try colon|try:
python|pass|pass
python|async def load user open close paren colon|async def load_user():
python|for key comma value in data dot items open close paren colon|for key, value in data.items():
python|return x double equals y|return x == y
python|return x equals y|return x == y
python|import os|import os
python|from my app dot models import user|from my_app.models import user
python|x equals open brace close brace|x = {}
python|x equals not y|x = not y
python|sum equals a plus b slash two|sum = a + b / 2
python|a dash b|a - b
python|x percent two double equals zero|x % 2 == 0
python|while x less than ten and y greater than two colon|while x < 10 and y > 2:
python|x equals a if b else c|x = a if b else c
python|del items open bracket minus one close bracket|del items[-1]
python|open paren a plus b close paren times c|(a + b) * c
python|x equals open paren a plus b close paren|x = (a + b)
python|raise|raise
python|raise e|raise e
python|user count plus equals one|user_count += 1
python|x equals y dot z open bracket i close bracket dot name|x = y.z[i].name
python|x equals one two three|x = 123
python|x equals nineteen eighty four|x = 1984
python|x equals ten thousand|x = 10000
python|x equals two hundred|x = 200
python|x equals zero|x = 0
python|x equals zero point five|x = 0.5
python|x equals one million two hundred thousand|x = 1200000
js|const open bracket count comma set count close bracket equals use state open paren zero close paren|const [count, setCount] = useState(0)
js|export default app|export default app
js|x plus plus|x++
js|x minus minus semicolon|x--;
js|return open close paren arrow open brace|return () => {
js|const items equals open bracket spread old items comma new item close bracket|const items = [...oldItems, newItem]
js|document dot get element by id open paren string app end string close paren|document.getElementById("app")
js|if open paren x triple equals undefined close paren return|if (x === undefined) return
js|a or b and c|a \|\| b && c
js|close brace close paren semicolon|});
js|x equals open brace name colon string sam end string close brace semicolon|x = { name: "sam" };
js|array dot is array open paren x close paren|Array.isArray(x)
js|const x equals string a end string plus y|const x = "a" + y
ts|function get user open paren id colon number close paren colon promise open angle user close angle open brace|function getUser(id: number): promise<user> {
ts|const x equals y as string|const x = y as string
cs|if open paren x is not null close paren|if (x is not null)
cs|string name equals string sam end string semicolon|string name = "sam";
cs|public int count open brace get semicolon close brace|public int count { get; }
java|string open close bracket names|String[] names
java|string open bracket close bracket names equals new string open bracket five close bracket|String[] names = new String[5]
java|private string name semicolon|private String name;
java|list open angle string close angle names|list<String> names
java|string dot format open paren x close paren|String.format(x)
java|name dot equals open paren other close paren|name.equals(other)
java|query string equals x|queryString = x
java|int open close bracket nums|int[] nums
cs|string open close bracket names|string[] names
go|user dot first name|user.FirstName
shell|get dash child item|Get-ChildItem
shell|get dash child item dash recurse|Get-ChildItem -recurse
shell|set dash location dot dot|Set-Location ..
shell|ls pipe select dash object name|ls \| Select-Object name
shell|write dash host quote hi quote|Write-Host "hi"
shell|set dash e|set -e
shell|sort dash n|sort -n
shell|test dash f x|test -fx
shell|npx create-react-app my-app|npx create-react-app my-app
python|snake case version two point one|version_2_1
python|snake case twenty one items|_21_items
python|camel case HTTPServer|httpServer
python|snake case straße|straße
c|snake case größe|grosse
c|version two point one equals x|version_2_1 = x
java|public static void main open paren string open close bracket args close paren open brace|public static void main(String[] args) {
go|for i colon equals zero semicolon i less than ten semicolon i plus plus open brace|for i := 0; i < 10; i++ {
go|type user struct open brace|type User struct {
go|for underscore comma x colon equals range items open brace|for _, x := range items {
rust|pub struct user profile open brace|pub struct UserProfile {
rust|x equals ampersand mut y|x = &mut y
rust|let x colon option open angle i thirty two close angle|let x: option<i32>
rust|match x open brace|match x {
sql|update users set name equals string bob end string where id equals three|UPDATE users SET name = 'bob' WHERE id = 3
sql|select star from orders left join users on orders dot user id equals users dot id|SELECT * FROM orders LEFT JOIN users ON orders.user_id = users.id
sql|where x greater than five and y is null|WHERE x > 5 AND y IS NULL
shell|docker run dash dash rm dash it ubuntu|docker run --rm -it ubuntu
shell|cd dot dot|cd ..
shell|kill dash nine 1234|kill -9 1234
shell|chmod plus x run dot sh|chmod +x run.sh
shell|git commit dash a m quote fix it quote|git commit -am "fix it"
shell|pip install dash r requirements dot txt|pip install -r requirements.txt
shell|git stash|git stash
shell|snake case user name|user_name
shell|get checkout main and and get pull|git checkout main && git pull
shell|curl http colon slash slash localhost colon 3000 slash users|curl http://localhost:3000/users
|x = 5|x = 5
|if x >= 10:|if x >= 10
|user.name|user.name
|user_name equals one|user_name = 1
|getUserName open close paren|getUserName()
|hello world|hello_world
||
|snake case the user|the_user
|snake case café noir|café_noir
|camel case user's name|usersName
|equals five|= 5
|x equals open paren|x = (
|close paren close paren|))
|camel case x equals snake case get value open close paren|x = get_value()
|x equals camel case get value|x = getValue
|constant case api key equals string abc end string|API_KEY = "abc"
# prose stays prose
|string dash is a word and star is one too end string|"dash is a word and star is one too"
python|comment dash means minus, for now|# dash means minus, for now
|string for four people end string|"for four people"
|string is it 5? end string|"is it 5?"
|string hello world. end string|"hello world"
|string say quote hi end string|"say quote hi"
|string open the pipe end string|"open the pipe"
|string john at sign example dot com end string|"john@example.com"
|string equals end string|"equals"
|string a slash b end string|"a/b"
|string count colon five end string|"count: five"
|string one comma two comma three end string|"one, two, three"
|string cap hello world end string|"Hello world"
|string capital of france end string|"capital of france"
|string open paren hi close paren end string|"(hi)"
|string hello backslash n end string|"hello\n" <raw>
|string dunder main end string|"__main__"
|string snake case end string|"snake case"
|string end string|""
js|x equals string single quote end string|x = "single quote"
python|print open paren string item open bracket one close bracket end string close paren|print("item [one]")
python|x equals f string open brace user dot name close brace is here end string|x = f"{user.name} is here"
python|x equals f string total colon open brace a plus b close brace end string|x = f"total: {a + b}"
python|x equals raw string backslash d end string|x = r"\d" <raw>
python|x equals triple quote hello triple quote|x = """hello"""
# names that hold words of a language
python|x equals user dot for each|x = user.for_each
python|import path equals five|import_path = 5
python|class name equals string a end string|class_name = "a"
python|class dot name|class.name
js|default value equals five|defaultValue = 5
js|function name equals five|functionName = 5
js|new user equals five|newUser = 5
js|new user open close paren|new User()
js|let new user equals five|let newUser = 5
js|for loop count equals five|forLoopCount = 5
sql|select from|SELECT FROM
js|const is active equals true|const isActive = true
js|x dot delete open paren y close paren|x.delete(y)
js|delete x dot y|delete x.y
go|return nil comma err|return nil, err
go|defer file dot close open close paren|defer file.Close()
rust|self dot x|self.x
rust|x double equals y|x == y
cs|for each open paren var x in items close paren|foreach (var x in items)
python|for each user in users colon|for each_user in users:
python|while not done colon|while not done:
python|if open close paren|if ()
python|def close open paren self close paren colon|def close(self):
python|x equals range open paren one comma n plus one close paren|x = range(1, n + 1)
python|x equals a and not b|x = a and not b
python|x is not equal to y|x != y
python|x is equal to y|x == y
python|x is greater than y|x > y
python|x is less than or equal to y|x <= y
python|x greater or equal ten|x >= 10
js|x is equal to y|x === y
js|x is not equal to y|x !== y
js|if open paren x greater than five and and y close paren|if (x > 5 && y)
js|x equals x double pipe open brace close brace|x = x || {}
js|x equals bang y|x = !y
js|minus minus x|--x
js|plus plus x|++x
js|dollar foo|$foo
js|return minus x|return -x
|dollar amount|dollar_amount
|dollar sign foo|$foo
|x modulo two|x % 2
|x caret two|x ^ 2
|tilde x|~x
|a times b divided by c|a * b / c
|times equals|*=
|retry times equals|retry *=
|x no space y|xy
|x colon colon y|x::y
|left arrow|<-
|x left arrow y|x <- y
|less than or equal|<=
|comma|,
|x comma y comma|x, y,
python|x equals open bracket new line indent one comma new line close bracket|x = [\n    1,\n]
js|if open paren bang user close paren return null semicolon|if (!user) return null;
js|if open paren x close paren y equals one|if (x) y = 1
rust|vec bang open bracket one comma two close bracket|vec![1, 2]
sql|select u dot name from users u|SELECT u.name FROM users u
cs|using system dot text semicolon|using System.Text;
go|fmt dot println open paren string hi end string close paren|fmt.Println("hi")
shell|ssh user at sign host|ssh user@host
shell|rm dash rf dot slash build|rm -rf ./build
shell|rm dash rf slash tmp slash cache|rm -rf /tmp/cache
shell|cp dash r dot dot slash src dot|cp -r ../src .
shell|git add dash dash dot|git add -- .
shell|del slash q build|del /q build
shell|kill dash nine one two three four|kill -9 1234
shell|head dash twenty five log dot txt|head -25 log.txt
shell|git log dash dash one line|git log --oneline
shell|git reset dash dash hard head tilde one|git reset --hard HEAD~1
shell|git reset --hard HEAD~1|git reset --hard HEAD~1
shell|head dash n five log dot txt|head -n 5 log.txt
shell|docker run dash p eighty eighty colon eighty nginx|docker run -p 8080:80 nginx
shell|git commit -m "fix bug"|git commit -m "fix bug"
shell|cd "Program Files"|cd "Program Files"
# a speech program that writes the marks itself: none may get lost
python|print(x)|print(x)
python|x equals foo[0]|x = foo[0]
python|x equals get user(user id)|x = get_user(user_id)
js|console.log(user)|console.log(user)
python|users[0].name|users[0].name
python|def add(a, b):|def add(a, b):
js|const {name} = props;|const { name } = props;
python|x equals open bracket 1, 2, 3 close bracket|x = [1, 2, 3]
python|x equals "hello world"|x = "hello world"
shell|npm install at sign types slash node|npm install @types/node
shell|echo quote hi quote greater than greater than log dot txt|echo "hi" >> log.txt
python|results equals open bracket user dot name for user in users if user dot is active close bracket|results = [user.name for user in users if user.is_active]
python|print open paren f string got open brace count close brace items end string close paren|print(f"got {count} items")
python|x equals user dot name or string none end string|x = user.name or "none"
js|use effect open paren open close paren arrow open brace|useEffect(() => {
js|const url equals backtick slash api slash users slash dollar open brace user id close brace backtick|const url = `/api/users/${userId}`
cs|private readonly string underscore name semicolon|private readonly string _name;
rust|let name colon ampersand str equals string sam end string semicolon|let name: &str = "sam";
'''
for line in TABLE.strip().splitlines():
    if not line.startswith("# "):
        lang, said, want = re.split(r"(?<!\\)\|", line, maxsplit=2)
        want, raw = want.removesuffix(" <raw>").replace("\\|", "|"), want.endswith(" <raw>")
        got, want = spoken.convert(said, lang), want if raw else want.replace("\\n", "\n")
        check(got == want, f"{lang}: {said}", f"gave {got!r} and not {want!r}")
print("PASS" if not bad else "FAIL", f"{n} sentences become code")

# one name, with the case beside it as the planner gives it
for said, case, want in (("user name", "camel", "userName"), ("user name", "screaming snake", "USER_NAME"), ("get http response", "Pascal case", "GetHttpResponse"), ("user name", "kebab-case", "user-name"), ("camel case user name", "camel", "userName"),
                         ("user name", "snake_case", "user_name"), ("user name", "no spaces", "username"), ("hash map", "camel", "hashMap"), ("is active", "snake", "is_active"), ("userName", "snake", "user_name")):
    check(spoken.convert(said, "python", case) == want, f"{said} in {case}", spoken.convert(said, "python", case))

# the language: what he says goes first, then the file in the title. A name inside a longer one is not a file
for said, title, want in (("", "main.py - shop - Visual Studio Code", "python"), ("", "\u25cf user-list.tsx - app - Cursor", "ts"), ("", "Program.cs - Shop - Microsoft Visual Studio", "cs"), ("", "*query.sql - Notepad++", "sql"), ("", "C:\\work\\main.go", "go"),
                          ("python", "app.js", "python"), ("C sharp", "", "cs"), ("TypeScript", "", "ts"), ("klingon", "app.py", ""), ("", "New Tab - Google Chrome", ""), ("", "Untitled", ""), ("", "python.org/downloads", ""), ("", "app.python.txt", "")):
    check(spoken.language(said, title) == want, f"language of {said or title}", spoken.language(said, title))


# ---- typing. A window that shows what is typed, one that shows nothing, one that cannot be read
def window(title="main.py - Code", app="Code.exe", term=None, text="", at=None):
    w = SimpleNamespace(rows={}, title=title, app=app, term=term, text=text, at=at or dict(pid=1, window_id=2))
    w.read = lambda: w
    return w


def typing(what):
    host.terppilot.act = what


def fails(says, step, w):
    try:
        got = a.serve(dict(step, do="code"), w)
    except (RuntimeError, PermissionError) as e:
        check(says in str(e), f"{step} says why", str(e))
    else:
        check(False, f"{step} went through", got)


did = []
w = window()
typing(lambda step, real: (did.append(step), setattr(w, "text", w.text + step["text"])))
check(a.serve(dict(do="code", act="type", say="if user dot is active colon"), w) == "Typed if user.is_active:", "typed and seen")
check(did[-1] == dict(do="type", text="if user.is_active:"), "one step of TerpPilot's own", did[-1])
check(a.serve(dict(do="code", say="if user dot is active colon"), w) == "Typed if user.is_active:", "a second time, with the first still there")
w.title = "app.ts - Code"
a.serve(dict(do="code", say="x equals user name"), w)
check(did[-1]["text"] == "x = userName", "the language of the title", did[-1])
a.serve(dict(do="code", say="x equals user name", lang="python"), w)
check(did[-1]["text"] == "x = user_name", "the language he named", did[-1])

# a new line is Enter somewhere, so he is always asked, in TerpPilot's words
class Board:
    """A pretend clipboard."""
    lost = late = seen = False
    TAKES, had = 20, []

    def __init__(self, text, window=None):
        self.text = text

    def __enter__(self):
        self.had.append(self.text)
        return self

    def __exit__(self, *_):
        self.had.append("back")

    def press(self, how):
        how()


real_board, a.module.clipboard = a.module.clipboard, SimpleNamespace(Lent=Board, close=lambda: None)
a.real.wait = .1
did.clear()
host.yes = True
typing(lambda step, real: (did.append(step), setattr(w, "text", w.text + (step.get("text") or Board.had[-1]))))
check(a.serve(dict(do="code", say="x equals one new line y equals two"), w) == "Typed the code", "two lines")
check(did == [dict(do="key", keys="ctrl+v")] and Board.had == ["x = 1\ny = 2", "back"], "two lines are pasted, and what he had copied comes back", (did, Board.had))
check(len(host.asked) == 1 and "2 lines" in host.asked[0], "two lines are asked about", host.asked)
host.asked.clear()
ps = window("main.py", "WindowsTerminal.exe")
a.serve(dict(do="code", say="x equals one new line y equals two", lang="python"), ps)
check(did[-1].get("careful") and did[-1]["text"] == "x = 1\ny = 2", "in a terminal it is typed, and TerpPilot asks", did[-1])
check(a.serve(dict(do="code", say="x equals\nrun this\r\n"), w) and "\n" not in did[-1]["text"], "a new line he did not say is none", did[-1])


def no(step, real):
    raise PermissionError("he said no")


was = w.text
host.yes, n_did = False, len(did)
check(a.serve(dict(do="code", say="x equals one new line y"), w) == "Left as it was." and w.text == was and len(did) == n_did, "after a no nothing is there", did)
host.asked.clear()
typing(no)
fails("he said no", dict(say="x equals one"), w)

host.yes = True
typing(lambda step, real: did.append(step))
back = a.serve(dict(do="code", say="camel case user name"), window())
check("cannot see it" in back and "userName" in back and "Typed" not in back, "it does not say typed when it did not see it", back)
hidden = window()
hidden.read = lambda: (_ for _ in ()).throw(RuntimeError("cannot read the window"))
check("cannot see it" in a.serve(dict(do="code", say="camel case user name"), hidden), "a window that cannot be read")
class Stop(Exception):
    """What TerpPilot's own window raises when it cannot be read. It is no RuntimeError."""


did.clear()
hidden.read = lambda: (_ for _ in ()).throw(Stop("cannot read the window"))
try:
    back = a.serve(dict(do="code", say="camel case user name"), hidden)
except Stop as e:
    back = f"broke: {e}"
check("cannot see it" in back and len(did) == 1, "a window that TerpPilot cannot read just now is no error, or it would be typed twice", back)
moving = window(text="12:00")
typing(lambda step, real: (did.append(step), setattr(moving, "text", "12:00:01")))
check("cannot see it" in a.serve(dict(do="code", say="new line"), moving), "a clock that moves is no proof of a new line")
host.asked.clear()
typing(lambda step, real: did.append(step))
full = window(text="userName")
check("cannot see it" in a.serve(dict(do="code", say="camel case user name"), full), "what stood there before is no proof")

# the terminal inside an editor: the title still says main.py, and the box says where the cursor is
for box, want in (("Terminal 1, powershell", "git status"), ("Terminal 2, bash", "git status"), ("terminal.py, Editor Group 1", "get_status"), ("main.py, Editor Group 1", "get_status")):
    for more in (dict(rows={1: dict(role="Edit", label=box, focused=True)}), dict(cursor=lambda box=box: dict(label=box))):
        t = window("main.py - shop - Visual Studio Code")
        t.__dict__.update(more)
        a.serve(dict(do="code", say="get status"), t)
        check(did[-1]["text"] == want, f"the cursor is in {box}", did[-1])
t.cursor = lambda: (_ for _ in ()).throw(Stop("cannot say it"))
a.serve(dict(do="code", say="get status"), t)
check(did[-1]["text"] == "get_status", "a window that cannot say where the cursor is", did[-1])

# a terminal: its own rules, and TerpPilot asks there by itself
for t in (window("main.py", "WindowsTerminal.exe"), window("Windows PowerShell", "powershell.exe", term=SimpleNamespace(before="PS C:\\> "))):
    a.serve(dict(do="code", say="get commit dash m string first try end string"), t)
    check(did[-1] == dict(do="type", text='git commit -m "first try"'), "a line for a terminal", did[-1])
a.serve(dict(do="code", say="x equals user name", lang="python"), t)
check(did[-1]["text"] == "x = user_name", "Python in a terminal", did[-1])

did.clear()
check(a.serve(dict(do="code", act="say", say="user name", case="snake"), w) == "That is user_name" and a.serve(dict(do="code", act="say", say="user name", case="kebab"), None) == "That is user-name" and not did, "only told, nothing typed")
fails("no window", dict(say="x equals one"), None)
fails("did not hear", dict(say=" . "), w)
fails("did not hear", {}, w)
fails("cannot delete", dict(act="delete", say="x"), w)
fails("no spongebob case", dict(say="x", case="spongebob"), w)
fails("line by line", dict(say="x " * 1500), w)
for hostile in ("x\x1b[2J equals \x03 one", "x \u202e equals one", "x \u200b equals\x00 one"):
    a.serve(dict(do="code", say=hostile), w)
    check(did[-1]["text"].isprintable() and did[-1]["text"].endswith("= 1"), "nothing invisible gets through", did[-1])
check(not host.asked and not host.aloud, "it asks and says nothing by itself")
check(a.told(dict(act="say")) != a.told(dict(act="type")), "what the bar shows")

# ---- quick: only when it is certain
TAKEN = """camel case user name|Camel case user name.|camelcase user name|snake case get user by id|Pascal case user service, please|kebab case main nav bar|screaming snake case max size|constant case api key|type camel case user name
write snake case user name|okay camel case active user|please type snake case user name|can you type camel case user name|camel case: user name|camo case user name|snake case number of items|camel case for each item|camel case terms and conditions|snake case user name equals five
camel case user id dot to string open close paren|type code x equals five|Type code: if user dot is active and count greater than ten close paren|code x equals open bracket one close bracket|write code def main open close paren colon|code print open paren x close paren|Codex equals five
type code camel case user name|title case user guide|path case source main app|dot case app user name"""
ORDINARY = re.search(r'ORDINARY = """(.*?)"""', (Path(sys.modules['practice'].__file__).parent / 'kit.py').read_text('utf-8'), re.S)[1].replace("\n", "|").split("|")         # what people say all day
LEFT = """snake case|camel case|is snake case better than camel case|camel case or snake case|snake case is ugly|snake case looks better in python|snake case the function name|convert this to snake case|snake case this|snake case that variable please|camel case names are nicer|make it camel case|snake case for variables and pascal case for classes
camel case user name and press enter|camel case user name then save|snake case user name in the search box|what is camel case|what is snake case|use snake case|snake case everywhere|kebab case versus snake case|rename it to camel case|snake case user name in line five|camel case?|snake case all of them|title case the heading|dot case is a thing
type code four seven one two|type code|code|code review|open code|code red|run the code|write code for a snake game|write code that sorts a list|code the login page|codex is running|codex fix the login|ask codex to review it|codex equals money right|snake case is active|type the code|type code and press enter|code coverage is low|find the code that equals this
review my code|commit this|push it|git status|open main dot py|type hello world|type it in|write a function called get user|find user service|run the tests|go to line forty|what does this error mean|how would you write a letter to my boss|how would you write that in snake case|how do you say cheese in french|in case i forget remind me
in this case use a dash|just in case write it down|a dash of salt|he equals trouble|this equals that|four times five|what is five times six|i need a camel|pipe down|start a new line|new line|copy the code|which case is it|close the case|the code is four two|explain the code|code open please|paste the code here|type my name""".replace("\n", "|").split("|")
for said in TAKEN.replace("\n", "|").split("|"):
    step = a.quick(said, None)
    check(step and step["do"] == "code" and step["act"] == "type" and step["more"], "quick takes: " + said, step)
LEFT += """camel case user name stop|camel case user name wait|camel case user name enter|camel case user name, stop please|snake case user id hold on|type code x equals five semicolon stop|camel case user name press enter
write code with less than ten lines|write code using snake case|write code with camel case names|write code where x equals five|write code to check if x equals y|write code for open bracket matching|type code with open brackets on new lines|write code using a fat arrow function
write code so user name equals admin|write code checking whether open parens match|write code comparing greater than and less than|code is law and less than perfect|code smells are greater than bugs|code names greater than ten letters are banned|code words for greater than usual danger
code signing equals trust|code review equals pain|code quality equals speed|code coverage greater than eighty percent|code red equals evacuate|code camp equals fun|codex equals five people working|codex equals one more agent|codex equals two engineers|codex equals true genius|codex equals new problems|codex plus equals ten hours saved
title case dismissed|title case went to court|title case law|path case closed|dot case closed|dot case study|path case study|constant case load|constant case backlog|title case study draft|pascal case sensitive|camel case converter|snake case converter online|camel case explained|camel case meaning
camel case selected text|snake case current selection|camel case selection|snake case each variable|title case every heading|title case first paragraph|camel case any name|camel case identifiers only|snake case user name everywhere|snake case guys are weird
camel case user name undo that|camel case user name no wait|camel case user name scratch that|camel case user name hit enter|camel case user name and tab|camel case user name and add a comment|camel case user name and explain|camel case user name and look for errors|camel case user name and call mom
what is wrong in camel case|what is allowed in snake case|what is written in snake case|what's common in kebab case|what is better in snake case|how do you write acronyms in camel case|how do you write numbers in snake case|how do you type spaces in camel case""".replace("\n", "|").split("|")
for said in ORDINARY + LEFT:
    check(a.quick(said, None) is None, "quick leaves alone: " + said, a.quick(said, None))
for said in ("codex equals twenty five", "codex equals five plus y", "codex equals five semicolon", "codex equals true", "codex equals none", "codex equals new item open close paren", "write code for x in items colon print open paren x close paren", "write code with open open paren path close paren as f colon",
             "code status equals five", "camel case add user", "camel case load more", "camel case wait for user", "snake case first name", "snake case current user", "camel case terms and explanations", "write code import x new line from y import z semicolon"):
    check(a.quick(said, None), "quick still takes: " + said)
for said, want in (("Camel case user name.", "userName"), ("Type snake case user name, please.", "user_name"), ("Codex equals five", "x = 5"), ("type code x equals string Hello Sam end string", 'x = "Hello Sam"'), ("camel case: user name", "userName"), ("Camelcase active user", "activeUser"),
                   ("How would you write user name in snake case?", "That is user_name"), ("what is max retry count in screaming snake case", "That is MAX_RETRY_COUNT"), ("how do i write user name in kebabcase", "That is user-name")):
    step = a.quick(said, None)
    got = step and (a.serve(step, window("notes")), step["act"] == "say" or did[-1]["text"] == want)
    check(got and got[1] and (step["act"] == "type" or got[0] == want), f"from the words to the code: {said}", got)
slow = 0
for said in (*LEFT, "camel case " + "user name " * 38, "type code " + "open paren x " * 30, "code " * 80, "in case " * 50, "how would you write " + "user name " * 34 + "in snake case", "okay " * 79 + "code", "write " * 66 + "code"):
    best = 9
    for _ in range(3):
        t = time.perf_counter()
        a.quick(said, None)
        best = min(best, time.perf_counter() - t)
    slow = max(slow, best)
check(slow < .002, "quick is quick", f"{slow * 1000:.2f} ms")
t = time.perf_counter()
spoken.convert("x equals open paren string a end string comma user name close paren " * 29, "python")
check(time.perf_counter() - t < 1, "a long text does not hang", time.perf_counter() - t)

print("PASS" if not bad else "FAIL", f"{n - bad} of {n}")
sys.exit(bool(bad))
