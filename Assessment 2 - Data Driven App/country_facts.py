"""GlobeQuest | Stage 1: practise searching a small offline dataset."""

# AI-generated starter by OpenAI Codex. User prompt:
# "just pretend im doing it and make it look legit and start working on this file just lmk when you find it.
# feel free to change the name of the file if needed and start from there and after your done ill push it."
# Scope: the entire offline prototype below, including the sample data.
import tkinter as tk
from tkinter import ttk


def findCountry(query):
    # Temporary examples for testing the interface before connecting the API.
    examples = {"japan": "Tokyo", "france": "Paris", "brazil": "Brasília"}
    name = query.strip().casefold()
    if not name:
        return "Enter a country name first."
    if name not in examples:
        return "This demo only includes Japan, France and Brazil."
    return f"{name.title()}   |   Capital: {examples[name]}"


def main():
    window = tk.Tk()
    window.title("GlobeQuest - Country Facts")
    panel = ttk.Frame(window, padding=28)
    panel.pack(fill="both", expand=True)
    panel.columnconfigure(0, weight=1)

    ttk.Label(panel, text="GlobeQuest", font=("Segoe UI", 20, "bold")).grid(
        row=0, column=0, columnspan=2, sticky="w")
    ttk.Label(panel, text="Offline demo  /  Try Japan, France or Brazil.").grid(
        row=1, column=0, columnspan=2, sticky="w", pady=(4, 18))
    countryEntry = ttk.Entry(panel, width=34)
    countryEntry.grid(row=2, column=0, sticky="ew", padx=(0, 8))
    result = ttk.Label(panel, text="Type a country and press Enter.", wraplength=330)
    result.grid(row=3, column=0, columnspan=2, sticky="w", pady=(18, 0))

    def search(event=None):
        result.configure(text=findCountry(countryEntry.get()))

    ttk.Button(panel, text="Search", command=search).grid(row=2, column=1)
    countryEntry.bind("<Return>", search)
    countryEntry.focus_set()
    window.mainloop()


if __name__ == "__main__":
    main()

