"""Which editor it is, and its keys.

Only what an editor does on Windows as it comes. Looked up on 25 December 2026:
  VS Code       https://code.visualstudio.com/docs/reference/default-keybindings, https://code.visualstudio.com/shortcuts/keyboard-shortcuts-windows.pdf
                and its own source, also for the words in its menus: https://github.com/microsoft/vscode/tree/main/src/vs
  Cursor        https://forum.cursor.com/t/cmd-k-vs-cmd-r-keyboard-shortcuts-default/1172: ctrl+k is its AI there, and what the chords begin with instead has changed more than once
  Windsurf      nothing about its keys beyond VS Code's was found, so it is taken for VS Code here
  JetBrains     https://www.jetbrains.com/help/idea/reference-keymap-win-default.html
                https://github.com/JetBrains/intellij-community/blob/master/platform/platform-resources/src/keymaps/%24default.xml
  Rider         https://www.jetbrains.com/help/rider/Keymaps_Comparison_Windows.html, https://www.jetbrains.com/help/rider/Run_for_the_first_time.html
  Visual Studio https://learn.microsoft.com/en-us/visualstudio/ide/default-keyboard-shortcuts-in-visual-studio
                https://visualstudio.microsoft.com/keyboard-shortcuts.pdf
                https://learn.microsoft.com/en-us/answers/questions/862080 (its terminal)
  Notepad++     https://github.com/notepad-plus-plus/notepad-plus-plus/blob/master/PowerEditor/src/Parameters.cpp (winKeyDefs, scintKeyDefs)
  Sublime Text  https://sublime-text-unofficial-documentation.readthedocs.io/en/latest/reference/keyboard_shortcuts_win.html
                https://intisy.github.io/keybinds/sublime (definition, references, back, tabs, folding, all matches: no list by its maker was found)
"""
import re

# What each is for, as it is said: "Pressed F12 to go to the definition."
FOR = dict(definition="go to the definition", implementation="go to the implementation", references="show the references", next_error="go to the next problem", previous_error="go to the previous problem",
           breakpoint="toggle a breakpoint", debug="start debugging", go_on="let the program go on", stop="stop debugging", over="step over", into="step into", out="step out",
           comment="comment that out", uncomment="take the comment marks away", format="format the file", fold="fold that part", unfold="unfold that part", fold_all="fold everything", unfold_all="unfold everything",
           duplicate="duplicate the line", up="move the line up", down="move the line down", delete="delete the line", next_match="add the next match", all_matches="select every match",
           split="split the editor", next_tab="go to the next tab", previous_tab="go to the previous tab", terminal="show the terminal", palette="open the list of commands", back="go back", forward="go forward",
           save_all="save all files", close="close this file", line="go to a line", file="open a file by its name", symbol="find a symbol", search="search in all files", rename="rename the symbol", command="run one of its commands")
# These mean the place in the code where the cursor is. In a terminal or a box beside it they would do something else.
HERE = set("definition implementation references breakpoint comment uncomment format fold unfold duplicate up down delete next_match all_matches rename".split())
MOVES = set("definition next_error previous_error next_tab previous_tab back forward".split())         # somewhere else, which can be read afterwards
# These change no file and run nothing, and by key or menu nobody is asked about them, so they are not asked about from the list of commands either. rename only opens its box there: the new name is asked about
LOOKS = MOVES | set("implementation references fold unfold fold_all unfold_all next_match all_matches split terminal rename".split())

way = lambda keys="", menu=(), command="", button="": dict(keys=keys, menu=tuple(menu.split(" > ")) if menu else (), command=command, button=button)

# VS Code and those made from it are pages, so there is a second way where a key cannot be pressed: the button, the menu, and last its list of commands.
CODE = dict(
    definition=way("f12", "Go > Go to Definition", "Go to Definition"), implementation=way("ctrl+f12", "Go > Go to Implementations", "Go to Implementations"),
    references=way("shift+f12", "Go > Go to References", "Go to References"),
    next_error=way("f8", "Go > Next Problem", "Go to Next Problem in Files (Error, Warning, Info)"), previous_error=way("shift+f8", "Go > Previous Problem", "Go to Previous Problem in Files (Error, Warning, Info)"),
    breakpoint=way("f9", "Run > Toggle Breakpoint", "Debug: Toggle Breakpoint"), debug=way("f5", "Run > Start Debugging", "Debug: Start Debugging"),
    go_on=way(button="Continue"), over=way(button="Step Over"), into=way(button="Step Into"), out=way(button="Step Out"), stop=way(button="Stop|Disconnect"),
    comment=way("ctrl+k ctrl+c", "Edit > Toggle Line Comment", "Add Line Comment"), uncomment=way("ctrl+k ctrl+u", "Edit > Toggle Line Comment", "Remove Line Comment"),
    format=way("shift+alt+f", "", "Format Document"), fold=way("ctrl+k ctrl+l", "", "Fold"), unfold=way("ctrl+k ctrl+l", "", "Unfold"),
    fold_all=way("ctrl+k ctrl+0", "", "Fold All"), unfold_all=way("ctrl+k ctrl+j", "", "Unfold All"),
    duplicate=way("shift+alt+down", "Selection > Copy Line Down", "Copy Line Down"), up=way("alt+up", "Selection > Move Line Up", "Move Line Up"), down=way("alt+down", "Selection > Move Line Down", "Move Line Down"),
    delete=way("ctrl+shift+k", "", "Delete Line"), next_match=way("ctrl+d", "Selection > Add Next Occurrence", "Add Selection To Next Find Match"),
    all_matches=way("ctrl+shift+l", "Selection > Select All Occurrences", "Select All Occurrences of Find Match"),
    split=way("", "View > Editor Layout > Split Right", "View: Split Editor", "Split Editor Right"),       # its key is ctrl+\, but the button says what it does
    next_tab=way("ctrl+pagedown", "", "View: Open Next Editor"), previous_tab=way("ctrl+pageup", "", "View: Open Previous Editor"),
    terminal=way("ctrl+`", "View > Terminal", "View: Toggle Terminal"), palette=way("ctrl+shift+p"), back=way("alt+left", "Go > Back", "Go Back"), forward=way("alt+right", "Go > Forward", "Go Forward"),
    save_all=way("", "File > Save All", "File: Save All Files"),         # its key is ctrl+k and then a bare s. If the first got lost, the s would stand in the code
    close=way("ctrl+w", "File > Close Editor", "View: Close Editor"), rename=way("f2", "", "Rename Symbol"),
    line=way("ctrl+g"), file=way("ctrl+p"), symbol=way("ctrl+shift+o"), search=way("ctrl+shift+f"), command=way("ctrl+shift+p"))
# Cursor: no ctrl+k in front of anything, and none of the others that its chat may have taken
CURSOR = dict(CODE, **{x: dict(CODE[x], keys="") for x in "comment uncomment fold unfold fold_all unfold_all delete all_matches".split()})

plain = lambda **keys: {x: way(k) for x, k in keys.items()}
JETBRAINS = plain(
    definition="ctrl+b", implementation="ctrl+alt+b", references="alt+f7", next_error="f2", previous_error="shift+f2", breakpoint="ctrl+f8", debug="shift+f9", go_on="f9", stop="ctrl+f2", over="f8", into="f7", out="shift+f8",
    comment="ctrl+/", uncomment="ctrl+/", format="ctrl+alt+l", fold="ctrl+minus", unfold="ctrl+plus", fold_all="ctrl+shift+minus", unfold_all="ctrl+shift+plus", duplicate="ctrl+d", up="shift+alt+up", down="shift+alt+down",
    delete="ctrl+y", next_match="alt+j", all_matches="ctrl+alt+shift+j", next_tab="alt+right", previous_tab="alt+left", terminal="alt+f12", palette="ctrl+shift+a", back="ctrl+alt+left", forward="ctrl+alt+right",
    save_all="ctrl+s", close="ctrl+f4", rename="shift+f6", line="ctrl+g", file="ctrl+shift+n", symbol="ctrl+alt+shift+n", search="ctrl+shift+f")
# Rider asks at its first start whether it should have the keys of Visual Studio, ReSharper or IntelliJ, and nobody can tell from outside. These are the same with Visual Studio's and IntelliJ's.
RIDER = {x: JETBRAINS[x] for x in "line search duplicate".split()}
STUDIO = plain(
    definition="f12", implementation="ctrl+f12", references="shift+f12", next_error="f8", breakpoint="f9", debug="f5", go_on="f5", stop="shift+f5", over="f10", into="f11", out="shift+f11",
    comment="ctrl+k ctrl+c", uncomment="ctrl+k ctrl+u", format="ctrl+k ctrl+d", fold="ctrl+m ctrl+m", unfold="ctrl+m ctrl+m", duplicate="ctrl+d", up="alt+up", down="alt+down", delete="ctrl+shift+l",
    next_match="shift+alt+.", all_matches="shift+alt+;", next_tab="ctrl+alt+pagedown", terminal="ctrl+`", palette="ctrl+q", back="ctrl+minus", forward="ctrl+shift+minus",
    save_all="ctrl+shift+s", close="ctrl+f4", rename="ctrl+r ctrl+r", line="ctrl+g", file="ctrl+t", search="ctrl+shift+f")
SUBLIME = plain(
    definition="f12", references="shift+f12", comment="ctrl+/", uncomment="ctrl+/", fold="ctrl+shift+[", unfold="ctrl+shift+]", unfold_all="ctrl+k ctrl+j", duplicate="ctrl+shift+d", up="ctrl+shift+up", down="ctrl+shift+down",
    delete="ctrl+shift+k", next_match="ctrl+d", all_matches="alt+f3", split="shift+alt+2", next_tab="ctrl+pagedown", previous_tab="ctrl+pageup", palette="ctrl+shift+p", back="alt+minus", forward="shift+alt+minus",
    close="ctrl+w", line="ctrl+g", file="ctrl+p", symbol="ctrl+r", search="ctrl+shift+f")
NOTEPAD = plain(
    comment="ctrl+k", uncomment="ctrl+shift+k", fold="ctrl+alt+f", unfold="ctrl+alt+shift+f", fold_all="alt+0", unfold_all="alt+shift+0", duplicate="ctrl+d", up="ctrl+shift+up", down="ctrl+shift+down", delete="ctrl+shift+l",
    next_tab="ctrl+pagedown", previous_tab="ctrl+pageup", save_all="ctrl+shift+s", close="ctrl+w", line="ctrl+g", search="ctrl+shift+f")
TOGGLES = {id(JETBRAINS): {"comment", "uncomment"}, id(SUBLIME): {"comment", "uncomment"}, id(STUDIO): {"fold", "unfold"}, id(CODE): {"fold", "unfold"}, id(CURSOR): {"comment", "uncomment"}}       # one key for both ways


class Editor:
    """kind: page (VS Code and its children), or java, wpf, sublime, npp. shell: a terminal can be open in it, and nobody can see from here whether that has the keyboard."""

    def __init__(self, name, kind, ways, shell=True):
        self.name, self.kind, self.ways, self.shell, self.toggles = name, kind, ways, shell, TOGGLES.get(id(ways), set())


IDEA = dict(idea="IntelliJ", pycharm="PyCharm", webstorm="WebStorm", phpstorm="PhpStorm", clion="CLion", goland="GoLand", rustrover="RustRover", datagrip="DataGrip", rubymine="RubyMine", dataspell="DataSpell", studio="Android Studio")
APPS = {"code": Editor("VS Code", "page", CODE), "code - insiders": Editor("VS Code Insiders", "page", CODE), "vscodium": Editor("VSCodium", "page", CODE), "codium": Editor("VSCodium", "page", CODE),
        "windsurf": Editor("Windsurf", "page", CODE), "windsurf - next": Editor("Windsurf", "page", CODE), "cursor": Editor("Cursor", "page", CURSOR),
        **{x + bits: Editor(name, "java", JETBRAINS) for x, name in IDEA.items() for bits in ("", "64")}, "rider": Editor("Rider", "java", RIDER), "rider64": Editor("Rider", "java", RIDER),
        "devenv": Editor("Visual Studio", "wpf", STUDIO), "sublime_text": Editor("Sublime Text", "sublime", SUBLIME, False), "notepad++": Editor("Notepad++", "npp", NOTEPAD, False)}


def which(window):
    """The editor that this window belongs to, or nothing. Only its program counts: any web page can call itself Visual Studio Code."""
    return APPS.get(re.sub(r"\.exe$", "", str(getattr(window, "app", "") or "").strip().casefold()))
