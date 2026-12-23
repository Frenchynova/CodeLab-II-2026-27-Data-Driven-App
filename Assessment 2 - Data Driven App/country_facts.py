"""GlobeQuest | Stage 6: add and remove favourite countries."""

# REST Countries, Countries API documentation: https://restcountries.com/docs/countries
import json
import tkinter as tk
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from http.client import HTTPException
from pathlib import Path
from tkinter import ttk
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen


# World Bank, Population, total (2025, CC BY 4.0):
# https://data.worldbank.org/indicator/SP.POP.TOTL
# Each example stores the flag code, capital, population, currency and language.
examples = {
    "japan": ("jp", "Tokyo", 123_366_734, "Japanese yen (JPY)", "Japanese"),
    "france": ("fr", "Paris", 68_720_337, "Euro (EUR)", "French"),
    "brazil": ("br", "Brasília", 212_812_405, "Brazilian real (BRL)", "Portuguese"),
}
userAgent = "GlobeQuest/0.6 (Python; educational country lookup)"


@dataclass
class Country:
    """Keep each fact separate so the results page can lay out its own rows."""
    name: str
    source: str
    facts: list[tuple[str, str]]
    flagData: bytes | None


def loadFlag(code):
    """Read a bundled flag or fetch a small PNG from the REST Countries flag CDN."""
    if not isinstance(code, str) or len(code) != 2 or not code.isascii() or not code.isalpha():
        return None
    code = code.lower()
    try:
        if code in ("jp", "fr", "br"):
            return (Path(__file__).parent / "flags" / f"{code}.png").read_bytes()
        # REST Countries, Flag CDN: https://restcountries.com/docs/countries#flag-cdn
        url = f"https://flags.restcountries.com/v5/w160/{code}.png"
        request = Request(url, headers={"User-Agent": userAgent})
        with urlopen(request, timeout=4) as response:
            return response.read(100_000)
    except (OSError, HTTPException):
        # The facts are still useful if the flag is unavailable.
        return None


def formatList(items, singular, plural):
    label = plural if len(items) > 1 else singular
    return label, ", ".join(items) or "None listed"


def formatFacts(capitals, population, currencies, languages, year=None):
    people = f"{population:,}" if type(population) is int else "Unknown"
    populationLabel = f"Population ({year})" if year else "Population"
    return [
        formatList(capitals, "Capital", "Capitals"),
        (populationLabel, people),
        formatList(currencies, "Currency", "Currencies"),
        formatList(languages, "Language", "Languages"),
    ]


def findCountry(query, apiKey="") -> Country | str:
    """Return a Country on success or a message the search page can display."""
    name = query.strip()
    if not name:
        return "Enter a country name first."

    # The public demo returns Canada even when another country is requested.
    apiKey = apiKey.strip()
    if not apiKey or apiKey == "rc_live_demo":
        if name.casefold() in examples:
            code, city, people, money, language = examples[name.casefold()]
            facts = formatFacts([city], people, [money], [language], year=2025)
            return Country(name.title(), "Offline example", facts, loadFlag(code))
        if name.casefold() != "canada":
            return "Enter a REST Countries API key to search for this country."
        apiKey = "rc_live_demo"

    url = "https://api.restcountries.com/countries/v5/names.common/"
    fields = "names.common,codes.alpha_2,capitals,population,currencies,languages"
    request = Request(url + quote(name, safe="") + "?response_fields=" + fields)
    request.add_header("User-Agent", userAgent)
    request.add_header("Accept", "application/json")
    request.add_unredirected_header("Authorization", f"Bearer {apiKey}")
    notFound = "Country not found. Check the spelling and use the full name."

    try:
        with urlopen(request, timeout=8) as response:
            data = json.load(response)["data"]
        if not data["objects"]:
            return notFound
        country = data["objects"][0]
        countryName = country["names"]["common"]
        if countryName.casefold() != name.casefold():
            return "The API returned a different country. Check your key and try again."
        capitals = [city["name"] for city in country.get("capitals") or []]
        languages = [item["name"] for item in country.get("languages") or []]
        currencies = []
        for item in country.get("currencies") or []:
            currency = item["name"]
            if item.get("code"):
                currency += f" ({item['code']})"
            currencies.append(currency)
        facts = formatFacts(capitals, country.get("population"), currencies, languages)
        code = (country.get("codes") or {}).get("alpha_2")
        source = "REST Countries demo" if "_demo" in data else "REST Countries"
        return Country(countryName, source, facts, loadFlag(code))
    except HTTPError as error:
        if error.code == 404:
            return notFound
        if error.code in (401, 403):
            return "Access denied. Check your API key and account limits."
        if error.code == 429:
            return "Too many searches. Wait a moment and try again."
        return "REST Countries is unavailable. Please try again later."
    except (OSError, HTTPException):
        return "Could not reach REST Countries. Check your internet connection."
    except (ValueError, KeyError, TypeError, AttributeError):
        return "Could not read the country data. Please try again."


class GlobeQuest:
    def __init__(self, window, worker):
        self.window = window
        self.worker = worker
        self.firstCountry = None
        self.favourites = []
        window.title("GlobeQuest - Country Facts")
        window.columnconfigure(0, weight=1)
        window.rowconfigure(1, weight=1)
        self.setStyles()
        self.makeHeader()

        self.searchPage = ttk.Frame(window, padding=(30, 24))
        self.factsPage = ttk.Frame(window, padding=(30, 24))
        self.buildSearch()
        self.searchPage.grid(row=1, column=0, sticky="nsew")
        window.bind("<Escape>", self.backToSearch)
        self.countryEntry.focus_set()
        window.update_idletasks()
        # Leave room for the favourite buttons on the comparison screen.
        window.minsize(window.winfo_reqwidth(), window.winfo_reqheight() + 44)

    def setStyles(self):
        style = ttk.Style(self.window)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), background="white", foreground="#16343b")
        style.configure("Title.TLabel", font=("Segoe UI", 19, "bold"))
        style.configure("Country.TLabel", font=("Segoe UI", 14, "bold"), foreground="#07695f")
        style.configure("Section.TLabel", font=("Segoe UI", 11, "bold"))
        style.configure("Note.TLabel", foreground="#50666e")
        style.configure("Error.TLabel", foreground="#a32a2a")
        style.configure("TEntry", padding=8, fieldbackground="#f7fafb", bordercolor="#b4c5c9")
        style.map("TEntry", bordercolor=[("focus", "#08796c")])
        style.configure("TButton", padding=(12, 8), background="#edf5f3", borderwidth=0)
        style.map("TButton", background=[("active", "#d4ebe5")])
        style.configure("Primary.TButton", background="#07695f", foreground="white")
        style.map("Primary.TButton", background=[("disabled", "#678883"), ("active", "#04534c")],
                  foreground=[("disabled", "white")])

    def makeHeader(self):
        bar = tk.Frame(self.window, bg="#133b41", padx=30, pady=15)
        bar.grid(row=0, column=0, sticky="ew")
        globe = tk.Canvas(bar, width=34, height=34, bg="#133b41", highlightthickness=0)
        globe.pack(side="left", padx=(0, 10))
        globe.create_oval(2, 2, 32, 32, outline="#84e2c1", width=2)
        globe.create_oval(10, 2, 24, 32, outline="#84e2c1", width=2)
        globe.create_line(2, 17, 32, 17, fill="#84e2c1", width=2)
        tk.Label(bar, text="GlobeQuest", bg="#133b41", fg="white",
                 font=("Segoe UI", 16, "bold")).pack(side="left")
        self.favouriteCount = tk.Label(bar, text="Favourites this session (0)",
                                       bg="#133b41", fg="#b9efdb", font=("Segoe UI", 10))
        self.favouriteCount.pack(side="right")

    def favouriteText(self, name):
        if name in self.favourites:
            return "★ Remove from favourites"
        return "☆ Add to favourites"

    def favouriteButton(self, parent, name):
        button = ttk.Button(parent, text=self.favouriteText(name), padding=(8, 5))
        button.configure(command=lambda: self.toggleFavourite(name, button))
        return button

    def toggleFavourite(self, name, button):
        if name in self.favourites:
            self.favourites.remove(name)
        else:
            self.favourites.append(name)
        button.configure(text=self.favouriteText(name))
        self.favouriteCount.configure(text=f"Favourites this session ({len(self.favourites)})")

    def buildSearch(self):
        page = self.searchPage
        page.columnconfigure(0, weight=1, minsize=380)
        self.searchTitle = ttk.Label(page, text="Find a country", style="Title.TLabel",
                                     wraplength=365)
        self.searchTitle.grid(row=0, column=0, sticky="w", pady=(0, 12))
        self.cancelButton = ttk.Button(page, text="Cancel", command=self.backToSearch)
        self.countryEntry = ttk.Entry(page, font=("Segoe UI", 12))
        self.countryEntry.grid(row=1, column=0, sticky="ew", padx=(0, 10))
        self.searchButton = ttk.Button(page, text="Search", style="Primary.TButton",
                                       command=self.search)
        self.searchButton.grid(row=1, column=1, sticky="nsew")
        self.hint = "Enter a full country name. Choose Compare on the results page."
        self.status = ttk.Label(page, text=self.hint, style="Note.TLabel", wraplength=460)
        self.status.grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 20))

        ttk.Label(page, text="Offline examples", style="Section.TLabel").grid(
            row=3, column=0, columnspan=2, sticky="w")
        choices = ttk.Frame(page)
        choices.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(8, 12))
        self.exampleButtons = []
        for index, (name, details) in enumerate(examples.items()):
            choices.columnconfigure(index, weight=1, uniform="examples")
            button = ttk.Button(choices, text=name.title(), compound="left",
                                command=lambda country=name: self.search(country.title()))
            self.setFlag(button, loadFlag(details[0]), 5)
            button.grid(row=0, column=index, sticky="ew", padx=(0 if index == 0 else 8, 0))
            self.exampleButtons.append(button)

        ttk.Separator(page).grid(row=5, column=0, columnspan=2, sticky="ew", pady=12)
        ttk.Label(page, text="REST Countries API key", style="Section.TLabel").grid(
            row=6, column=0, columnspan=2, sticky="w")
        self.keyEntry = ttk.Entry(page, show="*")
        self.keyEntry.grid(row=7, column=0, sticky="ew", padx=(0, 10), pady=8)
        ttk.Button(page, text="Get a key", command=lambda: webbrowser.open(
            "https://restcountries.com/sign-up")).grid(row=7, column=1, sticky="ew")
        ttk.Label(page, text="Use a key to search all countries. It isn't saved when you close the app.",
                  style="Note.TLabel", wraplength=460).grid(row=8, column=0, columnspan=2, sticky="w")
        self.demoButton = ttk.Button(page, text="Try the Canada demo without a key",
                                     command=lambda: self.search("Canada"))
        self.demoButton.grid(row=9, column=0, columnspan=2, sticky="ew", pady=(16, 0))
        for entry in (self.countryEntry, self.keyEntry):
            entry.bind("<Return>", lambda event: self.search())

    def setFlag(self, widget, imageData, scale):
        if imageData:
            try:
                # Tk needs a Python reference to keep the image visible.
                widget.photo = tk.PhotoImage(data=imageData, format="png").subsample(scale)
                widget.configure(image=widget.photo)
            except tk.TclError:
                # A broken image should leave the button or country name readable.
                widget.configure(image="")

    def search(self, example=None):
        if self.searchButton.instate(["disabled"]):
            return
        # Shortcuts deliberately use the samples, even when a personal key is filled in.
        if example:
            self.countryEntry.delete(0, "end")
            self.countryEntry.insert(0, example)
        name = self.countryEntry.get().strip()
        if self.firstCountry and name.casefold() == self.firstCountry.name.casefold():
            self.status.configure(text="Choose a different country to compare.", style="Error.TLabel")
            self.countryEntry.focus_set()
            self.countryEntry.selection_range(0, "end")
            return
        key = "" if example else self.keyEntry.get()
        self.setBusy(True)
        self.status.configure(text="Searching…", style="Note.TLabel")
        task = self.worker.submit(findCountry, name, key)
        self.checkSearch(task)

    def setBusy(self, busy):
        controls = [self.countryEntry, self.keyEntry, self.searchButton, self.demoButton,
                    self.cancelButton]
        for widget in controls + self.exampleButtons:
            widget.state(["disabled" if busy else "!disabled"])

    def checkSearch(self, task):
        # Only the main thread updates Tkinter, even for a slow request.
        if not task.done():
            self.window.after(75, self.checkSearch, task)
            return
        self.setBusy(False)
        if task.exception():
            self.status.configure(text="The search couldn't finish. Please try again.",
                                  style="Error.TLabel")
            self.countryEntry.focus_set()
            return
        result = task.result()
        if isinstance(result, str):
            self.status.configure(text=result, style="Error.TLabel")
            self.countryEntry.focus_set()
        elif self.firstCountry:
            self.showFacts(self.firstCountry, result)
            self.resetSearch()
        else:
            self.showFacts(result)

    def chooseSecond(self, country):
        # Keep the previous screen available if the user cancels the second search.
        self.firstCountry = country
        self.savedQuery = self.countryEntry.get()
        self.factsPage.grid_remove()
        self.searchPage.grid()
        self.searchTitle.configure(text=f"Compare with {country.name}")
        self.searchButton.configure(text="Compare")
        self.cancelButton.grid(row=0, column=1, sticky="ew", pady=(0, 12))
        self.status.configure(text="Enter a second country or choose an example.", style="Note.TLabel")
        self.countryEntry.delete(0, "end")
        self.countryEntry.focus_set()

    def resetSearch(self):
        self.firstCountry = None
        self.searchTitle.configure(text="Find a country")
        self.searchButton.configure(text="Search")
        self.cancelButton.grid_remove()
        self.status.configure(text=self.hint, style="Note.TLabel")

    def showFacts(self, country, second=None):
        page = self.factsPage
        for widget in page.winfo_children():
            widget.destroy()
        page.columnconfigure(0, minsize=140)
        page.columnconfigure(1, weight=1)
        if second:
            self.drawComparison(country, second)
        else:
            self.drawCountry(country)

        footerRow = page.grid_size()[1]
        self.back = ttk.Button(page, text="Back to search", command=self.backToSearch)
        self.back.grid(row=footerRow, column=0, sticky="w", padx=(0, 16), pady=(20, 0))
        ttk.Label(page, text="or press Esc", style="Note.TLabel").grid(
            row=footerRow, column=1, sticky="w", pady=(20, 0))
        action = "Change second country" if second else "Compare"
        ttk.Button(page, text=action, style="Primary.TButton",
                   command=lambda: self.chooseSecond(country)).grid(
            row=footerRow, column=2, sticky="e", pady=(20, 0))
        self.searchPage.grid_remove()
        page.grid(row=1, column=0, sticky="nsew")
        self.back.focus_set()

    def drawCountry(self, country):
        page = self.factsPage
        ttk.Label(page, text=country.name, style="Title.TLabel", wraplength=350).grid(
            row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(page, text=country.source, style="Note.TLabel").grid(
            row=1, column=0, columnspan=2, sticky="w")
        flag = ttk.Label(page, text="Flag unavailable", style="Note.TLabel")
        flag.grid(row=0, column=2, rowspan=2, sticky="e")
        self.setFlag(flag, country.flagData, 2)

        for index, (label, value) in enumerate(country.facts):
            row = 2 + index * 2
            ttk.Separator(page).grid(row=row, column=0, columnspan=3, sticky="ew", pady=14)
            ttk.Label(page, text=label, style="Note.TLabel").grid(
                row=row + 1, column=0, sticky="nw", padx=(0, 24))
            ttk.Label(page, text=value, style="Section.TLabel", wraplength=310).grid(
                row=row + 1, column=1, columnspan=2, sticky="w")
        self.favouriteButton(page, country.name).grid(
            row=page.grid_size()[1], column=0, columnspan=3, sticky="ew", pady=(16, 0))

    def drawComparison(self, first, second):
        table = ttk.Frame(self.factsPage)
        table.grid(row=0, column=0, columnspan=3, sticky="ew")
        ttk.Label(table, text="Country comparison", style="Title.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))

        # Shared grid rows keep both sides aligned even if one value wraps.
        for column, country in enumerate((first, second)):
            table.columnconfigure(column, weight=1, uniform="countries")
            inset = (0, 12) if column == 0 else (12, 0)
            heading = ttk.Label(table, text=country.name, style="Country.TLabel",
                                compound="left", wraplength=168)
            heading.grid(row=1, column=column, sticky="w", padx=inset)
            self.setFlag(heading, country.flagData, 4)
            ttk.Label(table, text=country.source, style="Note.TLabel").grid(
                row=2, column=column, sticky="w", padx=inset)
            for index, (label, value) in enumerate(country.facts):
                row = 3 + index * 3
                ttk.Separator(table).grid(row=row, column=column, sticky="ew",
                                          padx=inset, pady=(8, 4))
                ttk.Label(table, text=label, style="Note.TLabel").grid(
                    row=row + 1, column=column, sticky="w", padx=inset)
                ttk.Label(table, text=value, style="Section.TLabel", wraplength=215).grid(
                    row=row + 2, column=column, sticky="nw", padx=inset)
            self.favouriteButton(table, country.name).grid(
                row=3 + 3 * len(country.facts), column=column, sticky="ew", padx=inset, pady=(10, 0))

    def backToSearch(self, event=None):
        if self.firstCountry:
            if self.searchButton.instate(["disabled"]):
                return
            # Cancel restores the previous result or comparison without another lookup.
            self.resetSearch()
            self.countryEntry.delete(0, "end")
            self.countryEntry.insert(0, self.savedQuery)
            self.searchPage.grid_remove()
            self.factsPage.grid()
            self.back.focus_set()
            return
        if not self.factsPage.winfo_manager():
            return
        self.factsPage.grid_remove()
        self.searchPage.grid()
        self.status.configure(text=self.hint, style="Note.TLabel")
        self.countryEntry.focus_set()
        self.countryEntry.selection_range(0, "end")


def main():
    window = tk.Tk()
    with ThreadPoolExecutor(max_workers=1) as worker:
        GlobeQuest(window, worker)
        window.mainloop()


if __name__ == "__main__":
    main()

