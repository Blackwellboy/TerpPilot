"""Search scope through the real shortcut parser and a fake desktop."""
import pytest

from test_reflex import Screen, do, rows, web


@pytest.mark.parametrize("text", [
    "Google Project Canary in my personal notes",
    "Google from all of my notes for canary",
    "Search Google for all my files for Canary",
    "Search Google for the notes I took yesterday for Project Canary",
    "Search Google for the files I downloaded for budget",
    "Search Google for rent in the files I downloaded",
    "Search Google for rent in the notes I took yesterday",
    "Search Google for Project Canary on Finder",
    "Search Google for Project Canary in Downloads",
    "Search for Project Canary in my shared drive",
    "Search Google for Project Canary in Finder",
    "Search Google for Project Canary on the desktop",
    "Search YouTube for rent in our notes from yesterday",
    "Search for Project Canary using Finder",
    "Search for Project Canary with File Explorer",
    "Search for Project Canary via the file manager",
    "Search for Project Canary in Nautilus",
    "Search for Project Canary in Dolphin",
    "Search Thunar for Project Canary",
    "Search for Project Canary in my home directory",
    "Search for Project Canary in my Pictures",
    "Search Google for mis archivos de la renta",
    "Search Google for meinen Dateien für den Mietvertrag",
    "Search Google for mes fichiers de test",
    "Search Google for meus arquivos de teste",
    "Search Google for i miei file di prova",
])
@pytest.mark.parametrize("destination", ["default", "youtube", "box", "google_box"])
def test_personal_scope_even_with_a_named_engine(text, destination):
    draft = rows(("text", "Draft"))
    screen = {"default": Screen(draft), "youtube": web("https://www.youtube.com/", draft),
              "box": web(), "google_box": web("https://www.google.com/")}[destination]
    assert do(text, screen) is None


@pytest.mark.parametrize("topic", [
    "tips on Finder", "photos from the moon", "indexing in databases", "file formats",
    "mi amor", "history of Rome", "downloads for Windows", "notes for project alpha",
    "tutorials on OneNote for beginners", "hotels in Dolphin Bay", "Finding Nemo",
    "photos with Nemo", "notes I can play on piano", "files you need for installing Linux",
])
def test_public_topic_still_works(topic):
    step, = do("Search Google for " + topic, Screen())
    assert step.act == "search" and step["words"] == topic and step["url"].startswith("https://www.google.com/search?")


@pytest.mark.parametrize("topic", ["tips on Finder", "a tutorial on OneNote", "tutorials on Nautilus for beginners"])
def test_public_lesson_with_and_without_personal_scope(topic):
    step, = do("Search for " + topic, web())
    assert step.act == "search" and step["words"] == topic and step["id"] == 5
    assert do("Search for " + topic + " in my personal notes", web()) is None


@pytest.mark.parametrize("topic", [
    "Project Canary in my personal notes", "the files I downloaded for budget",
    "Project Canary in Finder", "tips on Finder", "Project Canary in Nautilus",
])
def test_full_literal_still_works(topic):
    step, = do('Search Google for "' + topic + '"', web("https://www.google.com/"))
    assert step.act == "search" and step["words"] == topic and step["id"] == 5
