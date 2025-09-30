from tkinter import *
import tkinter as ttk

root = Tk()
root.title("Traveler Headshots")

mainframe = ttk.Frame(root, padding=(3, 3, 12, 12))
mainframe.grid(column=0, row=0, sticky=(N, W, E, S))

ttk.Button(mainframe, text="Run Photo Editor", )

root.mainloop()