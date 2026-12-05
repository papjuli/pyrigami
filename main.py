"""
Start the app for drawing a multipolygon and computing the folds that cut it
out by fold-and-cut (see src/app.py).

Run with: python main.py
"""

import tkinter as tk

from src.app import PolygonApp

if __name__ == "__main__":
    root = tk.Tk()
    PolygonApp(root)
    root.mainloop()
