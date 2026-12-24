import json
import os
import textwrap
from datetime import datetime


LINE_WIDTH = 70


def print_title(title):
    print()
    print("=" * LINE_WIDTH)
    print(title.center(LINE_WIDTH))
    print("=" * LINE_WIDTH)


def print_line(char="-"):
    print(char * LINE_WIDTH)


def print_wrapped(text):
    for paragraph in text.split("\n"):
        if paragraph.strip() == "":
            print()
        else:
            print(textwrap.fill(paragraph, LINE_WIDTH))


def ask_text(prompt, allow_empty=False):
    while True:
        answer = input(prompt).strip()
        if answer != "" or allow_empty:
            return answer
        print("Please write something.")


def ask_number(prompt, smallest, biggest):
    while True:
        answer = input(prompt).strip()
        try:
            number = int(answer)
            if smallest <= number <= biggest:
                return number
        except ValueError:
            pass
        print(f"Please enter a number between {smallest} and {biggest}.")


def ask_yes_no(prompt):
    while True:
        answer = input(prompt + " (y/n): ").strip().lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print("Please answer with y or n.")


def make_id(text):
    result = ""
    for letter in text.strip().lower():
        if letter.isalnum():
            result += letter
        elif letter in " -_":
            result += "_"
    return result


def same_case(text):
    # Turkish has four i letters (I, ı, İ, i). lower() mixes them up,
    # so we count all of them as "i" when we compare texts.
    for letter in "Iıİ":
        text = text.replace(letter, "i")
    return text.lower()


def name_key(name):
    key = "".join(letter for letter in same_case(name) if letter.isalnum())
    return key if key else "reader"


def pause():
    input("\nPress Enter to continue...")


class Page:
    def __init__(self, page_id, text, item_reward=None):
        if page_id.strip() == "":
            raise ValueError("Page id can not be empty")
        self._page_id = page_id
        self._text = text
        self._item_reward = item_reward

    @property
    def page_id(self):
        return self._page_id

    @property
    def text(self):
        return self._text

    @property
    def item_reward(self):
        return self._item_reward

    @property
    def choices(self):
        return []

    def is_ending(self):
        return False

    def get_targets(self):
        return []

    def get_endings(self):
        return []

    def get_needed_items(self):
        return []

    def show(self, reader_name):
        print()
        print_line()
        print_wrapped(self._text.replace("{name}", reader_name))
        print_line()

    def to_dict(self):
        return {
            "type": "page",
            "id": self._page_id,
            "text": self._text,
            "item": self._item_reward,
        }


class Story:
    def __init__(self, title, author, start_page_id="start", description=""):
        if title.strip() == "":
            raise ValueError("Story title can not be empty")
        self._title = title
        self._author = author
        self._start_page_id = start_page_id
        self._description = description
        self._pages = {}
        self._characters = []

    @property
    def title(self):
        return self._title

    @property
    def author(self):
        return self._author

    @property
    def description(self):
        return self._description

    @property
    def start_page_id(self):
        return self._start_page_id

    @property
    def characters(self):
        return list(self._characters)

    def add_page(self, page):
        if page.page_id in self._pages:
            raise ValueError(f"There is already a page called '{page.page_id}'")
        self._pages[page.page_id] = page

    def replace_page(self, page):
        self._pages[page.page_id] = page

    def get_page(self, page_id):
        return self._pages.get(page_id)

    def get_all_pages(self):
        return list(self._pages.values())

    def page_count(self):
        return len(self._pages)

    def add_character(self, character):
        self._characters.append(character)

    def get_all_endings(self):
        endings = []
        for page in self._pages.values():
            endings.extend(page.get_endings())
        return endings

    def count_endings(self):
        return len(self.get_all_endings())

    def check_links(self):
        problems = []
        if self._start_page_id not in self._pages:
            problems.append(f"Start page '{self._start_page_id}' does not exist.")

        for page in self._pages.values():
            targets = page.get_targets()
            if not page.is_ending() and len(targets) == 0:
                problems.append(f"Page '{page.page_id}' has no choices and is not an ending.")
            for target in targets:
                if target not in self._pages:
                    problems.append(f"Page '{page.page_id}' goes to '{target}' but that page does not exist.")

        if self.count_endings() == 0:
            problems.append("The story has no ending.")
        return problems

    def check_items(self):
        warnings = []
        given = set()
        for page in self._pages.values():
            if page.item_reward:
                given.add(same_case(page.item_reward))

        for page in self._pages.values():
            for item in page.get_needed_items():
                if same_case(item) not in given:
                    warnings.append(f"Page '{page.page_id}' needs the item '{item}', "
                                    f"but no page gives it.")

        titles = [ending.title for ending in self.get_all_endings()]
        for title in set(titles):
            if titles.count(title) > 1:
                warnings.append(f"More than one ending is called '{title}'.")
        return warnings

    def get_file_name(self):
        name = ""
        for letter in self._title.lower():
            if letter.isalnum():
                name += letter
            elif letter == " ":
                name += "_"
        if name.strip("_") == "":
            name = "story"
        return name + ".json"

    def to_dict(self):
        return {
            "title": self._title,
            "author": self._author,
            "description": self._description,
            "start": self._start_page_id,
            "characters": [c.to_dict() for c in self._characters],
            "pages": [p.to_dict() for p in self._pages.values()],
        }

    def __str__(self):
        return f"{self._title} (by {self._author}) - {self.page_count()} pages, {self.count_endings()} endings"


class StoryCreator:
    def __init__(self, save_manager):
        self._save_manager = save_manager

    def create_story(self):
        print_title("CREATE YOUR OWN STORY")
        print("You will write your story page by page.")
        print("Every page has choices (A, B, ...) that go to other pages,")
        print("or it is an ending page. The first page is always called 'start'.")
        print("Tip: write {name} in the text and it becomes the reader's name.\n")

        title = ask_text("Story title: ")
        author = ask_text("Your name (author): ")
        description = ask_text("Short description (one sentence): ", allow_empty=True)
        story = Story(title, author, "start", description)

        if self._save_manager.story_exists(story.get_file_name()):
            if not ask_yes_no("A story with this title already exists. Overwrite it?"):
                print("OK, nothing was saved.")
                return None

        self.add_characters(story)
        self.write_pages(story)

        problems = story.check_links()
        while problems:
            print("\nThe story has some problems and can not be saved:")
            for problem in problems:
                print(" -", problem)
            print("You can fix this by turning one of your pages into an ending.")
            if ask_yes_no("Do you want to do that now?"):
                self.add_missing_ending(story)
                problems = story.check_links()
            elif ask_yes_no("Are you sure? Everything you wrote will be lost"):
                return None

        self._save_manager.save_story(story)
        print_line()
        print(f"Your story '{story.title}' was saved! ({story.page_count()} pages, "
              f"{story.count_endings()} endings)")

        warnings = story.check_items()
        if warnings:
            print("\nBe careful, some things may not work as you want:")
            for warning in warnings:
                print(" -", warning)
        print("You can read it from the main menu now.")
        return story

    def add_characters(self, story):
        print_line()
        if not ask_yes_no("Do you want to add characters to your story?"):
            return
        while True:
            name = ask_text("Character name: ")
            role = ask_text("Role (friend, helper, villain ...): ")
            description = ask_text("Describe the character (Enter to skip): ", allow_empty=True)
            story.add_character(StoryCharacter(name, role, description))
            print(f"{name} was added.")
            if not ask_yes_no("Add another character?"):
                break

    def write_pages(self, story):
        pages_to_write = [story.start_page_id]
        while len(pages_to_write) > 0:
            page_id = pages_to_write.pop(0)
            if story.get_page(page_id) is not None:
                continue
            if len(pages_to_write) > 0:
                print(f"\n(Pages waiting to be written: {', '.join(pages_to_write)})")
            page = self.create_page(page_id)
            story.add_page(page)
            for target in page.get_targets():
                if story.get_page(target) is None and target not in pages_to_write:
                    pages_to_write.append(target)

    def create_page(self, page_id):
        print_line()
        print(f"Writing page: '{page_id}'")
        text = self.ask_page_text()
        item = ask_text("Does the reader find an item on this page? Write its name (Enter = no item): ",
                        allow_empty=True)
        if item == "":
            item = None

        print("What kind of page is this?")
        print("  1) A page with choices")
        print("  2) An ending page")
        kind = ask_number("Choose 1 or 2: ", 1, 2)
        if kind == 1:
            return self.create_choice_page(page_id, text, item)
        return self.create_ending_page(page_id, text, item)

    def ask_page_text(self):
        print("Write the text of the page. Press Enter on an empty line when you finish.")
        lines = []
        while True:
            line = input("> ")
            if line.strip() == "":
                if len(lines) > 0:
                    break
                print("The page can not be empty, write at least one line.")
                continue
            lines.append(line)
        return "\n".join(lines)

    def create_choice_page(self, page_id, text, item):
        page = ChoicePage(page_id, text, item_reward=item)
        count = ask_number(f"How many choices? (1-{len(LETTERS)}): ", 1, len(LETTERS))
        for i in range(count):
            print(f"\nChoice {LETTERS[i]}:")
            choice_text = ask_text("  What does the choice say? ")
            while True:
                target = make_id(ask_text("  Which page does it go to? (short name like 'dark cave'): "))
                if target == "":
                    print("  Please use letters or numbers.")
                elif target == page_id:
                    print("  A choice can not go to the same page.")
                else:
                    break
            needed = ask_text("  Is an item needed for this choice? Write its name (Enter = no): ",
                              allow_empty=True)
            page.add_choice(Choice(choice_text, target, needed if needed else None))
        return page

    def add_missing_ending(self, story):
        pages = [page for page in story.get_all_pages() if page.page_id != story.start_page_id]
        print("\nWhich page should be an ending? (Its text stays, its choices are removed.)")
        for i, page in enumerate(pages):
            print(f"  {i + 1}) {page.page_id}")
        page = pages[ask_number("Choose: ", 1, len(pages)) - 1]
        story.replace_page(self.create_ending_page(page.page_id, page.text, page.item_reward))

    def ask_ending(self, allowed_types):
        print("Ending type:")
        for i, ending_type in enumerate(allowed_types):
            print(f"  {i + 1}) {ending_type}")
        number = ask_number("Choose: ", 1, len(allowed_types))
        title = ask_text("Ending title: ")
        text = ask_text("Last sentence of the ending: ")
        return create_ending(allowed_types[number - 1], title, text)

    def create_ending_page(self, page_id, text, item):
        ending = self.ask_ending(["happy", "sad", "normal"])
        secret_ending = None
        secret_item = None
        if ask_yes_no("Add a SECRET ending here? (only readers with a special item will see it)"):
            secret_item = ask_text("Which item is needed for the secret ending? ")
            title = ask_text("Secret ending title: ")
            secret_text = ask_text("Last sentence of the secret ending: ")
            secret_ending = create_ending("secret", title, secret_text)
        return EndingPage(page_id, text, ending, secret_ending, secret_item, item_reward=item)


LETTERS = "ABCD"


class Choice:
    def __init__(self, text, target_page_id, required_item=None):
        self._text = text
        self._target_page_id = target_page_id
        self._required_item = required_item

    @property
    def text(self):
        return self._text

    @property
    def target_page_id(self):
        return self._target_page_id

    @property
    def required_item(self):
        return self._required_item

    def is_available(self, inventory):
        if self._required_item is None:
            return True
        return inventory.has_item(self._required_item)

    def to_dict(self):
        return {"text": self._text, "target": self._target_page_id, "requires": self._required_item}

    @staticmethod
    def from_dict(data):
        return Choice(data["text"], data["target"], data.get("requires"))


class ChoicePage(Page):
    def __init__(self, page_id, text, choices=None, item_reward=None):
        super().__init__(page_id, text, item_reward)
        self._choices = []
        if choices:
            for choice in choices:
                self.add_choice(choice)

    def add_choice(self, choice):
        if len(self._choices) >= len(LETTERS):
            raise ValueError(f"A page can have max {len(LETTERS)} choices")
        self._choices.append(choice)

    @property
    def choices(self):
        return list(self._choices)

    def get_targets(self):
        return [choice.target_page_id for choice in self._choices]

    def get_needed_items(self):
        return [choice.required_item for choice in self._choices if choice.required_item]

    def to_dict(self):
        data = super().to_dict()
        data["type"] = "choice"
        data["choices"] = [choice.to_dict() for choice in self._choices]
        return data


class StoryPlayer:
    def __init__(self, story, reader, current_page_id=None, history=None):
        self._story = story
        self._reader = reader
        self._new_item = None
        if current_page_id is None:
            self._current_page_id = story.start_page_id
            self._history = []
            self._enter_page(story.start_page_id)
        else:
            self._current_page_id = current_page_id
            self._history = list(history) if history else [current_page_id]

    @property
    def story(self):
        return self._story

    @property
    def reader(self):
        return self._reader

    @property
    def current_page_id(self):
        return self._current_page_id

    @property
    def history(self):
        return list(self._history)

    def get_current_page(self):
        return self._story.get_page(self._current_page_id)

    def _enter_page(self, page_id):
        self._current_page_id = page_id
        self._history.append(page_id)
        self._new_item = None
        page = self.get_current_page()
        if page is not None and page.item_reward:
            if self._reader.collect(page.item_reward):
                self._new_item = page.item_reward

    def get_choices(self):
        page = self.get_current_page()
        if page is None or page.is_ending():
            return []
        return page.choices

    def choose(self, number):
        choices = self.get_choices()
        if number < 1 or number > len(choices):
            return False
        choice = choices[number - 1]
        if not choice.is_available(self._reader.inventory):
            return False
        if self._story.get_page(choice.target_page_id) is None:
            return False
        self._enter_page(choice.target_page_id)
        return True

    def has_open_choice(self):
        for choice in self.get_choices():
            if choice.is_available(self._reader.inventory):
                return True
        return False

    def is_finished(self):
        page = self.get_current_page()
        return page is not None and page.is_ending()

    def get_ending(self):
        if not self.is_finished():
            return None
        return self.get_current_page().decide_ending(self._reader, self._history)

    def show_choices(self):
        print("What will you do?")
        for i, choice in enumerate(self.get_choices()):
            choice_text = choice.text.replace("{name}", self._reader.name)
            line = f"  {LETTERS[i]}) {choice_text}"
            if not choice.is_available(self._reader.inventory):
                line += f"   [locked - you need: {choice.required_item}]"
            print(line)
        print()
        print("  I) My bag   P) Characters   S) Save   Q) Quit to menu")

    def play(self, save_manager=None, tracker=None):
        name = self._reader.name
        show_page = True
        while True:
            page = self.get_current_page()
            if page is None:
                print(f"Error: page '{self._current_page_id}' is missing in this story!")
                return "quit"

            if show_page:
                page.show(name)
                if self._new_item:
                    print(f">> You found something: {self._new_item}! It is now in your bag.")
                    self._new_item = None
                show_page = False

            if page.is_ending():
                ending = self.get_ending()
                ending.show(name)
                print(f"You visited {len(self._history)} pages in this adventure.")
                if tracker is not None:
                    if tracker.add_found(name, self._story.title, ending.title):
                        print("NEW ending added to your collection!")
                    found_titles = tracker.get_found(name, self._story.title)
                    found = 0
                    for story_ending in self._story.get_all_endings():
                        if story_ending.title in found_titles:
                            found += 1
                    print(f"You have found {found} of {self._story.count_endings()} endings in this story.")
                return "finished"

            if len(self.get_choices()) == 0:
                print("This page has no choices, so the story stops here.")
                return "quit"

            if not self.has_open_choice():
                print("Oh no, every way is locked and you can not go on.")
                print("Start the story again and try to find the items you need.")
                return "quit"

            self.show_choices()
            answer = input("Your choice: ").strip().upper()

            if answer == "I":
                self._reader.inventory.show()
            elif answer == "P":
                self.show_characters()
            elif answer == "S":
                if save_manager is None:
                    print("Saving is not possible right now.")
                else:
                    path = save_manager.save_progress(self)
                    print(f"Progress saved! ({path})")
                    keep = input("Do you want to keep reading? (y/n): ").strip().lower()
                    if keep not in ("y", "yes"):
                        return "saved"
            elif answer == "Q":
                return "quit"
            elif len(answer) == 1 and answer in LETTERS[:len(self.get_choices())]:
                number = LETTERS.index(answer) + 1
                choice = self.get_choices()[number - 1]
                if self.choose(number):
                    show_page = True
                elif not choice.is_available(self._reader.inventory):
                    print(f"This way is locked. You need: {choice.required_item}")
                else:
                    print("Something is wrong with this choice, please try another one.")
            else:
                print("I did not understand. Please type a letter from the list.")

    def show_characters(self):
        print()
        print_line()
        print_wrapped(self._reader.introduce())
        for character in self._story.characters:
            print_wrapped("- " + character.introduce())
        print_line()


class Item:
    def __init__(self, name, description=""):
        self._name = name
        self._description = description

    @property
    def name(self):
        return self._name

    @property
    def description(self):
        return self._description

    def __str__(self):
        if self._description:
            return f"{self._name} - {self._description}"
        return self._name


class Inventory:
    def __init__(self):
        self.__items = []

    def add_item(self, item):
        if self.has_item(item.name):
            return False
        self.__items.append(item)
        return True

    def has_item(self, item_name):
        for item in self.__items:
            if same_case(item.name) == same_case(item_name):
                return True
        return False

    def remove_item(self, item_name):
        for item in self.__items:
            if same_case(item.name) == same_case(item_name):
                self.__items.remove(item)
                return True
        return False

    def get_item_names(self):
        return [item.name for item in self.__items]

    def is_empty(self):
        return len(self.__items) == 0

    def __len__(self):
        return len(self.__items)

    def show(self):
        print("\n--- Your bag ---")
        if self.is_empty():
            print("Your bag is empty.")
        else:
            for item in self.__items:
                print(" *", item)
        print("----------------")


class Character:
    def __init__(self, name):
        self.name = name

    @property
    def name(self):
        return self._name

    @name.setter
    def name(self, value):
        if value is None or value.strip() == "":
            raise ValueError("Name can not be empty")
        self._name = value.strip()

    def introduce(self):
        return f"Hello, I am {self._name}."

    def to_dict(self):
        return {"name": self._name}


class Reader(Character):
    def __init__(self, name):
        super().__init__(name)
        self.inventory = Inventory()

    def collect(self, item_name, description=""):
        return self.inventory.add_item(Item(item_name, description))

    def introduce(self):
        return f"I am {self.name}, the hero of this story! I have {len(self.inventory)} item(s) in my bag."


class StoryCharacter(Character):
    def __init__(self, name, role, description=""):
        super().__init__(name)
        self._role = role
        self._description = description

    @property
    def role(self):
        return self._role

    @property
    def description(self):
        return self._description

    def introduce(self):
        text = f"{self.name} ({self._role})"
        if self._description:
            text += f": {self._description}"
        return text

    def to_dict(self):
        data = super().to_dict()
        data["role"] = self._role
        data["description"] = self._description
        return data

    @staticmethod
    def from_dict(data):
        return StoryCharacter(data["name"], data.get("role", "friend"), data.get("description", ""))


BASE_FOLDER = os.path.dirname(os.path.abspath(__file__))
STORY_FOLDER = os.path.join(BASE_FOLDER, "stories")
SAVE_FOLDER = os.path.join(BASE_FOLDER, "saves")


def page_from_dict(data):
    page_type = data.get("type", "page")
    if page_type == "choice":
        choices = [Choice.from_dict(c) for c in data.get("choices", [])]
        return ChoicePage(data["id"], data["text"], choices, data.get("item"))
    if page_type == "ending":
        secret = None
        if "secret_ending" in data:
            secret = ending_from_dict(data["secret_ending"])
        return EndingPage(data["id"], data["text"], ending_from_dict(data["ending"]),
                          secret, data.get("secret_item"), data.get("secret_page"),
                          data.get("item"))
    return Page(data["id"], data["text"], data.get("item"))


def story_from_dict(data):
    story = Story(data["title"], data.get("author", "unknown"),
                  data.get("start", "start"), data.get("description", ""))
    for character_data in data.get("characters", []):
        story.add_character(StoryCharacter.from_dict(character_data))
    for page_data in data["pages"]:
        story.add_page(page_from_dict(page_data))
    return story


class SaveManager:
    def __init__(self, story_folder=STORY_FOLDER, save_folder=SAVE_FOLDER):
        self._story_folder = story_folder
        self._save_folder = save_folder
        os.makedirs(self._story_folder, exist_ok=True)
        os.makedirs(self._save_folder, exist_ok=True)

    @property
    def save_folder(self):
        return self._save_folder

    def save_story(self, story):
        path = os.path.join(self._story_folder, story.get_file_name())
        with open(path, "w", encoding="utf-8") as file:
            json.dump(story.to_dict(), file, indent=2, ensure_ascii=False)
        return path

    def story_exists(self, file_name):
        return os.path.exists(os.path.join(self._story_folder, file_name))

    def load_story(self, file_name):
        path = os.path.join(self._story_folder, file_name)
        try:
            with open(path, "r", encoding="utf-8") as file:
                data = json.load(file)
            return story_from_dict(data)
        except FileNotFoundError:
            print(f"Story file '{file_name}' was not found.")
        except (json.JSONDecodeError, KeyError, ValueError, TypeError, AttributeError) as error:
            print(f"Story file '{file_name}' is broken: {error}")
        return None

    def list_stories(self):
        result = []
        for file_name in sorted(os.listdir(self._story_folder)):
            if not file_name.endswith(".json"):
                continue
            try:
                with open(os.path.join(self._story_folder, file_name), "r", encoding="utf-8") as file:
                    data = json.load(file)
                if isinstance(data, dict):
                    result.append((file_name, str(data.get("title", file_name))))
            except (ValueError, OSError):
                pass
        return result

    def _save_file_name(self, reader_name, story_file):
        return name_key(reader_name) + "_" + story_file

    def save_progress(self, player):
        story_file = player.story.get_file_name()
        data = {
            "reader": player.reader.name,
            "story_file": story_file,
            "story_title": player.story.title,
            "current_page": player.current_page_id,
            "history": player.history,
            "inventory": player.reader.inventory.get_item_names(),
            "saved_at": datetime.now().strftime("%d.%m.%Y %H:%M"),
        }
        file_name = self._save_file_name(player.reader.name, story_file)
        path = os.path.join(self._save_folder, file_name)
        with open(path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2, ensure_ascii=False)
        return file_name

    def list_saves(self, reader_name=None):
        saves = []
        for file_name in sorted(os.listdir(self._save_folder)):
            if not file_name.endswith(".json") or file_name == "endings_found.json":
                continue
            try:
                with open(os.path.join(self._save_folder, file_name), "r", encoding="utf-8") as file:
                    data = json.load(file)
            except (ValueError, OSError):
                continue
            if not isinstance(data, dict) or not isinstance(data.get("reader"), str):
                continue
            if reader_name is not None and name_key(data["reader"]) != name_key(reader_name):
                continue
            data.setdefault("story_title", file_name)
            data.setdefault("saved_at", "?")
            data["file"] = file_name
            saves.append(data)
        return saves

    def load_progress(self, save_file):
        try:
            with open(os.path.join(self._save_folder, save_file), "r", encoding="utf-8") as file:
                data = json.load(file)
        except (ValueError, OSError):
            print("This save file can not be opened.")
            return None

        try:
            story = self.load_story(data["story_file"])
            if story is None:
                return None
            if story.get_page(data["current_page"]) is None:
                print("The story was changed and this save does not fit anymore.")
                return None
            reader = Reader(data["reader"])
            for item_name in data.get("inventory", []):
                reader.collect(item_name)
            return StoryPlayer(story, reader, data["current_page"], data.get("history", []))
        except (KeyError, TypeError, ValueError, AttributeError):
            print("This save file is broken.")
            return None

    def find_save(self, reader_name, story):
        file_name = self._save_file_name(reader_name, story.get_file_name())
        if os.path.exists(os.path.join(self._save_folder, file_name)):
            return file_name
        for save in self.list_saves(reader_name):
            if save.get("story_file") == story.get_file_name():
                return save["file"]
        return None

    def delete_save(self, save_file):
        path = os.path.join(self._save_folder, save_file)
        if os.path.exists(path):
            os.remove(path)
            return True
        return False


class Ending:
    def __init__(self, title, text):
        self._title = title
        self._text = text

    @property
    def title(self):
        return self._title

    @property
    def text(self):
        return self._text

    def get_type(self):
        return "normal"

    def get_stars(self):
        return 2

    def get_message(self):
        return "The End. Try again to find another ending!"

    def show(self, reader_name):
        print()
        print("*" * LINE_WIDTH)
        print(f"  THE END - {self._title}".center(LINE_WIDTH))
        print("*" * LINE_WIDTH)
        print_wrapped(self._text.replace("{name}", reader_name))
        print()
        print(self.get_message())
        print("Stars: " + "* " * self.get_stars())
        print("*" * LINE_WIDTH)

    def to_dict(self):
        return {"type": self.get_type(), "title": self._title, "text": self._text}


class HappyEnding(Ending):
    def get_type(self):
        return "happy"

    def get_stars(self):
        return 3

    def get_message(self):
        return "Hooray! You found a HAPPY ending!"


class SadEnding(Ending):
    def get_type(self):
        return "sad"

    def get_stars(self):
        return 1

    def get_message(self):
        return "Oh no... This was not the best path. Go back and try a different choice!"


class SecretEnding(Ending):
    def get_type(self):
        return "secret"

    def get_stars(self):
        return 5

    def get_message(self):
        return "WOW!!! You found a SECRET ending! Only very clever readers find this one."


ENDING_TYPES = {
    "happy": HappyEnding,
    "sad": SadEnding,
    "secret": SecretEnding,
    "normal": Ending,
}


def create_ending(ending_type, title, text):
    ending_class = ENDING_TYPES.get(ending_type, Ending)
    return ending_class(title, text)


def ending_from_dict(data):
    return create_ending(data.get("type", "normal"), data["title"], data["text"])


class EndingPage(Page):
    def __init__(self, page_id, text, ending, secret_ending=None,
                 secret_item=None, secret_page=None, item_reward=None):
        super().__init__(page_id, text, item_reward)
        if secret_ending is not None and secret_item is None and secret_page is None:
            raise ValueError("A secret ending needs a secret item or a secret page")
        self._ending = ending
        self._secret_ending = secret_ending
        self._secret_item = secret_item
        self._secret_page = secret_page

    @property
    def ending(self):
        return self._ending

    @property
    def secret_item(self):
        return self._secret_item

    def is_ending(self):
        return True

    def get_endings(self):
        if self._secret_ending is None:
            return [self._ending]
        return [self._ending, self._secret_ending]

    def get_needed_items(self):
        if self._secret_item:
            return [self._secret_item]
        return []

    def decide_ending(self, reader, history):
        if self._secret_ending is None:
            return self._ending
        if self._secret_item is not None and not reader.inventory.has_item(self._secret_item):
            return self._ending
        if self._secret_page is not None and self._secret_page not in history:
            return self._ending
        return self._secret_ending

    def to_dict(self):
        data = super().to_dict()
        data["type"] = "ending"
        data["ending"] = self._ending.to_dict()
        if self._secret_ending is not None:
            data["secret_ending"] = self._secret_ending.to_dict()
            data["secret_item"] = self._secret_item
            data["secret_page"] = self._secret_page
        return data


class EndingTracker:
    def __init__(self, file_path):
        self._file_path = file_path
        self._found = {}
        self._load()

    def _load(self):
        try:
            with open(self._file_path, "r", encoding="utf-8") as file:
                data = json.load(file)
            self._found = self._read_found(data)
        except FileNotFoundError:
            self._found = {}
        except (ValueError, TypeError, AttributeError):
            # Keep the broken file, so the old collection is not overwritten.
            backup = self._file_path + datetime.now().strftime(".broken_%Y%m%d_%H%M%S")
            os.replace(self._file_path, backup)
            print("Your endings collection could not be read, so a new one was started.")
            print(f"The old file was kept here: {backup}")
            self._found = {}

    def _read_found(self, data):
        found = {}
        for reader_name, stories in data.items():
            reader_stories = found.setdefault(name_key(reader_name), {})
            for story_title, endings in stories.items():
                if not isinstance(endings, list):
                    raise ValueError("Endings must be a list")
                titles = reader_stories.setdefault(story_title, [])
                for title in endings:
                    if title not in titles:
                        titles.append(title)
        return found

    def _save(self):
        with open(self._file_path, "w", encoding="utf-8") as file:
            json.dump(self._found, file, indent=2, ensure_ascii=False)

    def add_found(self, reader_name, story_title, ending_title):
        key = name_key(reader_name)
        stories = self._found.setdefault(key, {})
        endings = stories.setdefault(story_title, [])
        if ending_title in endings:
            return False
        endings.append(ending_title)
        self._save()
        return True

    def get_found(self, reader_name, story_title):
        return list(self._found.get(name_key(reader_name), {}).get(story_title, []))


def choice_page(page_id, text, choices, item=None):
    page = ChoicePage(page_id, text, item_reward=item)
    for data in choices:
        page.add_choice(Choice(*data))
    return page


def make_teddy_story():
    story = Story("The Lost Teddy Bear", "NEXUS Team",
                  description="Teddy is missing! Follow the paw prints into the Whispering Forest.")
    story.add_character(StoryCharacter("Teddy", "lost toy", "Your oldest and softest friend."))
    story.add_character(StoryCharacter("Grandma Rose", "helper", "She always knows what you need."))
    story.add_character(StoryCharacter("Mia", "wise owl", "She sees everything from the tall trees."))
    story.add_character(StoryCharacter("Mr. Fox", "lonely fox", "Quick, clever and a little bit naughty."))

    story.add_page(choice_page(
        "start",
        "{name} wakes up on a sunny Saturday morning and looks for Teddy. But Teddy is not on the "
        "pillow! There are small muddy paw prints on the floor. They go out of the back door and "
        "towards the Whispering Forest.",
        [("Follow the paw prints into the forest right now", "forest"),
         ("Go and ask Grandma Rose first", "grandma")]))

    story.add_page(choice_page(
        "grandma",
        "Grandma Rose is in the kitchen making pancakes. \"Teddy is gone?\" she says. \"Then you "
        "must be brave. The forest is dark in some places, so take my old flashlight with you.\"",
        [("Thank Grandma and run to the forest", "forest")],
        item="Flashlight"))

    story.add_page(choice_page(
        "forest",
        "The Whispering Forest is full of birds and tall trees. The path splits into three. "
        "On a branch above you sits Mia the owl. To the left there is a dark tunnel under the "
        "roots of an old oak. To the right you can hear the river.",
        [("Ask Mia the owl for help", "owl"),
         ("Go into the dark tunnel", "tunnel", "Flashlight"),
         ("Walk to the river", "river")]))

    story.add_page(choice_page(
        "owl",
        "\"Hoo-hoo! Good morning, {name},\" says Mia. \"I saw Mr. Fox carrying something soft and "
        "brown to his den. Take this feather. If you ever need me, just hold it up high.\"",
        [("Go to the fox's den", "fox_den"),
         ("Walk to the river instead", "river")],
        item="Owl Feather"))

    story.add_page(choice_page(
        "river",
        "At the river you see Teddy! He is sitting on a small log and the log is floating away "
        "with the water. Teddy looks very scared.",
        [("Jump into the water to grab him", "end_splash"),
         ("Run along the river to the little bridge", "bridge")]))

    story.add_page(EndingPage(
        "end_splash",
        "SPLASH! The water is very cold and fast. You climb out quickly, but the log is already "
        "far away. You walk home wet and sad.",
        SadEnding("A Cold Swim", "Next time, maybe there is a smarter way to help Teddy.")))

    story.add_page(EndingPage(
        "bridge",
        "You run faster than ever and reach the bridge before the log. You lie down on the "
        "bridge, reach down and... got him! Teddy is safe in your arms.",
        HappyEnding("Saved at the Bridge", "You walk home together and Grandma makes extra pancakes "
                                           "for the hero of the day."),
        secret_ending=SecretEnding("Flying Home", "You hold Mia's feather up high. Mia flies down, "
                                                  "grows as big as a horse and carries you and Teddy "
                                                  "home over the treetops!"),
        secret_item="Owl Feather"))

    story.add_page(EndingPage(
        "tunnel",
        "With Grandma's flashlight you walk through the tunnel. At the end there is a hidden "
        "meadow, and there is Teddy! He is having a picnic with rabbits, squirrels and hedgehogs. "
        "\"I only wanted to make new friends,\" Teddy whispers.",
        SecretEnding("The Secret Picnic", "The animals invite you too. Now every Saturday you and "
                                          "Teddy have a secret picnic in the forest.")))

    story.add_page(choice_page(
        "fox_den",
        "In front of the den sits Mr. Fox. He is holding Teddy very tight. \"I found him,\" says "
        "the fox, \"and I have no friends to play with. Please don't take him away.\"",
        [("Shout at the fox and pull Teddy away", "end_pull"),
         ("Invite Mr. Fox to come and play with you and Teddy", "end_friends")]))

    story.add_page(EndingPage(
        "end_pull",
        "You pull Teddy so hard that his arm tears a little. Mr. Fox runs away crying. You have "
        "Teddy back, but your heart feels heavy.",
        SadEnding("A Torn Arm", "Grandma sews Teddy's arm. Maybe being kind would have been better.")))

    story.add_page(EndingPage(
        "end_friends",
        "Mr. Fox's eyes shine. He gives Teddy back and the three of you play hide and seek until "
        "the sun goes down.",
        HappyEnding("A New Friend", "Now you have Teddy AND a new best friend in the forest.")))
    return story


def make_kitten_story():
    story = Story("The Star Kitten", "NEXUS Team",
                  description="A tiny kitten made of starlight fell from the sky. Can you take her home?")
    story.add_character(StoryCharacter("Pip", "star kitten", "A small glowing kitten who misses her home."))
    story.add_character(StoryCharacter("The Moon Rabbits", "bakers", "They bake the best cakes in space."))
    story.add_character(StoryCharacter("Bolt", "lonely robot", "He lives alone on a tiny planet."))
    story.add_character(StoryCharacter("The Star Queen", "ruler of the stars", "Pip's mother."))

    story.add_page(choice_page(
        "start",
        "One night {name} sees something glowing in the garden. It is a tiny kitten made of "
        "starlight! \"I am Pip,\" she says. \"I fell from the sky and I want to go home to the "
        "Star Palace.\"",
        [("Build a rocket from cardboard boxes", "rocket"),
         ("Make a wish on a shooting star", "wish")]))

    story.add_page(choice_page(
        "rocket",
        "You build a great rocket with boxes, tape and a colander for a helmet. Before you go, "
        "you take the old star map from Dad's desk. 3... 2... 1... LIFT OFF!",
        [("Fly to the Moon first", "moon"),
         ("Fly straight to the stars", "asteroids")],
        item="Star Map"))

    story.add_page(choice_page(
        "wish",
        "You close your eyes and wish. A shooting star stops above the garden and turns into a "
        "long glowing ladder up to the sky.",
        [("Climb the ladder with Pip", "moon"),
         ("Wait for a bigger star", "end_sleepy")]))

    story.add_page(EndingPage(
        "end_sleepy",
        "You wait and wait... and your eyes get heavy. When you wake up, it is morning. The "
        "ladder is gone and so is Pip. Only a little glowing paw print is left on the grass.",
        SadEnding("Too Sleepy", "Sometimes you have to take a chance when it comes.")))

    story.add_page(choice_page(
        "moon",
        "The Moon is white and quiet. Behind a crater you find the Moon Rabbits. They are "
        "baking moon cakes for a big party and they look very busy.",
        [("Help the rabbits bake", "bakery"),
         ("Just ask for the way and leave", "asteroids")]))

    story.add_page(choice_page(
        "bakery",
        "You mix, you stir and you put sprinkles on everything. The rabbits are so happy that "
        "they give you a warm moon cake for the trip.",
        [("Say goodbye and fly on", "asteroids")],
        item="Moon Cake"))

    story.add_page(choice_page(
        "asteroids",
        "Oh no! In front of you there is a field of big rocks flying around. The Star Palace is "
        "on the other side.",
        [("Use the star map to find a safe way", "palace", "Star Map"),
         ("Fly through very fast", "end_bump"),
         ("Go the long way around", "planet")]))

    story.add_page(EndingPage(
        "end_bump",
        "BONK! A rock hits the rocket and you spin and spin... and land back in your garden. "
        "Pip is okay, but she is still far away from home.",
        SadEnding("Bumpy Ride", "Pip says: \"Let's try again tomorrow, but more carefully!\"")))

    story.add_page(choice_page(
        "planet",
        "The long way goes past a tiny planet. There lives Bolt, a little robot. \"Nobody ever "
        "visits me,\" he beeps sadly.",
        [("Stay and play with Bolt", "end_bolt"),
         ("Ask Bolt to come with you", "palace")]))

    story.add_page(EndingPage(
        "end_bolt",
        "You play with Bolt for hours. Pip waves and flies home alone, because she can see the "
        "palace from here. Bolt is very happy to have a friend.",
        Ending("Bolt's Best Friend", "Pip got home by herself, and you made a lonely robot smile.")))

    story.add_page(EndingPage(
        "palace",
        "The Star Palace shines like a thousand lamps. The Star Queen runs out and hugs Pip. "
        "\"Thank you, {name}! You brought my daughter home.\"",
        HappyEnding("Home Among the Stars", "The Queen gives you a star necklace. When you look at "
                                            "the sky at night, Pip always winks at you."),
        secret_ending=SecretEnding("Honorary Star", "You share your moon cake with the Queen. She "
                                                    "loves it so much that she makes you an honorary "
                                                    "star. Now you can visit Pip every night!"),
        secret_item="Moon Cake"))
    return story


def make_toyshop_story():
    story = Story("The Midnight Toy Shop", "NEXUS Team",
                  description="When the clock strikes twelve, the toys in Mr. Bloom's shop wake up.")
    story.add_character(StoryCharacter("Captain Tin", "toy soldier", "The brave leader of the toys."))
    story.add_character(StoryCharacter("Rosie", "rag doll", "Kind and a little bit shy."))
    story.add_character(StoryCharacter("Jack", "jack-in-the-box", "He drives the toy train. Very loud!"))
    story.add_character(StoryCharacter("Grumpy", "old robot", "Nobody plays with him anymore."))

    story.add_page(choice_page(
        "start",
        "{name} falls asleep in the reading corner of Mr. Bloom's Toy Shop. When the clock "
        "strikes twelve... DONG! ... the toys open their eyes and start to move!",
        [("Hide behind the bookshelf and watch", "hide"),
         ("Jump up and say hello to the toys", "hello")]))

    story.add_page(choice_page(
        "hide",
        "From behind the shelf you hear the toys talking. \"The music box is broken! Without "
        "its song we can not have our midnight dance.\" Next to your foot something shines: a "
        "tiny golden key. You put it in your pocket.",
        [("Come out and say hello", "hello")],
        item="Golden Key"))

    story.add_page(choice_page(
        "hello",
        "Captain Tin and Rosie the rag doll look at you with big eyes. \"A child! Can you help "
        "us?\" asks Rosie. \"The key of our music box is gone. Without music there is no dance.\"",
        [("Look in the toy train", "train"),
         ("Look in the storybook corner", "books"),
         ("Climb up to the top shelf", "shelf")]))

    story.add_page(choice_page(
        "train",
        "Jack-in-the-box drives you around the shop on the toy train. CHOO CHOO! He did not see "
        "the key, but he gives you a tiny screwdriver. \"Maybe this helps!\"",
        [("Go to the music box", "music_box")],
        item="Tiny Screwdriver"))

    story.add_page(choice_page(
        "books",
        "The storybooks open by themselves and whisper: \"Grumpy the old robot took the key. "
        "He is sitting in the dark corner.\"",
        [("Visit Grumpy the robot", "robot"),
         ("Go back to the music box", "music_box")]))

    story.add_page(choice_page(
        "shelf",
        "You climb higher and higher. The shelf starts to wobble...",
        [("Keep climbing to the top", "end_fall"),
         ("Climb down carefully", "hello")]))

    story.add_page(EndingPage(
        "end_fall",
        "Whoops! You fall down, right into a big box of soft teddy bears. It is so soft that "
        "you fall asleep. When you wake up, it is morning and the toys don't move anymore.",
        SadEnding("Soft Landing", "Did the toys ever dance again? You will never know...")))

    story.add_page(choice_page(
        "robot",
        "In the dark corner sits Grumpy. He is holding the music box key. \"Everybody dances "
        "and nobody asks me,\" he says.",
        [("Ask Grumpy to join the dance", "robot_friend"),
         ("Grab the key and run", "end_chase")]))

    story.add_page(choice_page(
        "robot_friend",
        "Grumpy is so surprised that he smiles for the first time in years. \"Really? Then take "
        "the key, friend!\"",
        [("Run to the music box with Grumpy", "music_box")],
        item="Music Box Key"))

    story.add_page(EndingPage(
        "end_chase",
        "You grab the key but Grumpy starts to beep very loud. BEEP BEEP BEEP! The lights go on "
        "and Mr. Bloom comes down the stairs in his pyjamas. All the toys freeze.",
        SadEnding("Caught!", "Mr. Bloom takes you home. Next time, maybe ask nicely?")))

    story.add_page(choice_page(
        "music_box",
        "The old music box stands in the middle of the shop. All the toys are waiting.",
        [("Wind it up with the music box key", "end_dance", "Music Box Key"),
         ("Fix it with the tiny screwdriver", "end_fixed", "Tiny Screwdriver"),
         ("Sing the song yourself", "end_sing")]))

    story.add_page(EndingPage(
        "end_dance",
        "Click, click, click. The music box plays its beautiful song and all the toys dance, "
        "even Grumpy!",
        HappyEnding("The Midnight Dance", "You dance until the sun comes up. Best night ever!"),
        secret_ending=SecretEnding("The Tiny Ballroom", "Your golden key opens a secret door in the "
                                                        "music box. You become toy-sized and dance in "
                                                        "a tiny ballroom made of gold!"),
        secret_item="Golden Key"))

    story.add_page(EndingPage(
        "end_fixed",
        "You open the music box and turn a small screw. It plays again, a bit slow, but the toys "
        "don't care. They dance!",
        HappyEnding("Little Mechanic", "Captain Tin makes you the official toy shop mechanic.")))

    story.add_page(EndingPage(
        "end_sing",
        "You sing as loud as you can. The toys dance for a while, but after ten songs your voice "
        "is gone.",
        Ending("A Short Dance", "It was fun, but the music box is still broken...")))
    return story


def get_sample_stories():
    return [make_teddy_story(), make_kitten_story(), make_toyshop_story()]


def create_sample_stories(save_manager, overwrite=False):
    created = 0
    for story in get_sample_stories():
        if overwrite or not save_manager.story_exists(story.get_file_name()):
            save_manager.save_story(story)
            created += 1
    return created


class MainMenu:
    def __init__(self):
        self.save_manager = SaveManager()
        self.tracker = EndingTracker(os.path.join(self.save_manager.save_folder, "endings_found.json"))
        self.creator = StoryCreator(self.save_manager)
        self.reader_name = None
        self.running = True
        create_sample_stories(self.save_manager)

    def run(self):
        self.show_welcome()
        self.reader_name = ask_text("What is your name, reader? ")
        print(f"\nNice to meet you, {self.reader_name}! Let's start.")
        while self.running:
            self.show_menu()
            option = ask_number("Choose an option: ", 0, 6)
            self.handle_option(option)

    def show_welcome(self):
        print_title("NEXUS - INTERACTIVE STORY BUILDER")
        print("Welcome! Here YOU decide what happens in the story.".center(70))
        print("Make choices, collect items and find all the endings.".center(70))
        print()

    def show_menu(self):
        print_title(f"MAIN MENU  (reader: {self.reader_name})")
        print("  1) Read a story")
        print("  2) Continue a saved story")
        print("  3) Create a new story")
        print("  4) List all stories")
        print("  5) My endings collection")
        print("  6) Change reader")
        print("  0) Exit")
        print_line()

    def handle_option(self, option):
        if option == 1:
            self.read_story()
        elif option == 2:
            self.continue_story()
        elif option == 3:
            self.creator.create_story()
            pause()
        elif option == 4:
            self.list_stories()
            pause()
        elif option == 5:
            self.show_endings()
            pause()
        elif option == 6:
            self.reader_name = ask_text("New reader name: ")
        elif option == 0:
            self.exit_program()

    def choose_story(self):
        stories = self.save_manager.list_stories()
        if len(stories) == 0:
            print("There are no stories yet. Create one first!")
            return None
        print("\nStories:")
        for i, (file_name, title) in enumerate(stories):
            print(f"  {i + 1}) {title}")
        print("  0) Back")
        number = ask_number("Which story? ", 0, len(stories))
        if number == 0:
            return None
        return self.save_manager.load_story(stories[number - 1][0])

    def read_story(self):
        story = self.choose_story()
        if story is None:
            return

        old_save = self.save_manager.find_save(self.reader_name, story)
        if old_save is not None:
            if ask_yes_no("You have a saved game in this story. Continue from there?"):
                player = self.save_manager.load_progress(old_save)
                if player is not None:
                    self.play(player)
                    return
                print("So we start the story from the beginning.")

        print_title(story.title)
        if story.description:
            print_wrapped(story.description)
        print(f"Written by: {story.author}")
        if story.characters:
            print("\nCharacters in this story:")
            for character in story.characters:
                print_wrapped("  - " + character.introduce())
        pause()

        player = StoryPlayer(story, Reader(self.reader_name))
        self.play(player)

    def continue_story(self):
        saves = self.save_manager.list_saves(self.reader_name)
        if len(saves) == 0:
            print(f"\n{self.reader_name}, you have no saved stories.")
            pause()
            return
        print("\nYour saved stories:")
        for i, save in enumerate(saves):
            print(f"  {i + 1}) {save['story_title']} - saved on {save['saved_at']}")
        print("  0) Back")
        number = ask_number("Which one? ", 0, len(saves))
        if number == 0:
            return
        player = self.save_manager.load_progress(saves[number - 1]["file"])
        if player is not None:
            print("Welcome back! Here is where you stopped:")
            self.play(player)
        else:
            pause()

    def play(self, player):
        if player is None:
            return
        result = player.play(self.save_manager, self.tracker)
        if result == "finished":
            save_file = self.save_manager.find_save(player.reader.name, player.story)
            if save_file is not None:
                self.save_manager.delete_save(save_file)
        elif result == "quit":
            print("You left the story. (Tip: press S next time to save your progress.)")
        pause()

    def list_stories(self):
        print_title("ALL STORIES")
        for file_name, title in self.save_manager.list_stories():
            story = self.save_manager.load_story(file_name)
            if story is not None:
                print(" *", story)
                if story.description:
                    print_wrapped("   " + story.description)

    def show_endings(self):
        print_title(f"ENDINGS COLLECTION OF {self.reader_name.upper()}")
        total_found = 0
        total = 0
        for file_name, title in self.save_manager.list_stories():
            story = self.save_manager.load_story(file_name)
            if story is None:
                continue
            found = self.tracker.get_found(self.reader_name, story.title)
            endings = story.get_all_endings()
            found_here = 0
            for ending in endings:
                if ending.title in found:
                    found_here += 1
            total_found += found_here
            total += len(endings)
            print(f"\n{story.title}: {found_here}/{len(endings)} endings")
            for ending in endings:
                if ending.title in found:
                    print(f"   [x] {ending.title} ({ending.get_type()})")
                else:
                    print("   [ ] ???")
        print_line()
        print(f"Total: {total_found}/{total} endings found.")

    def exit_program(self):
        print(f"\nGoodbye, {self.reader_name}! Come back for more adventures.")
        self.running = False


def main():
    try:
        MainMenu().run()
    except (KeyboardInterrupt, EOFError):
        print("\n\nProgram closed. Bye!")


if __name__ == "__main__":
    main()
