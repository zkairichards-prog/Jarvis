"""Visual system for JARVIS. Native Tk controls with consistent accessible styling."""
import tkinter as tk
from tkinter import ttk
from math import sin, cos, pi

BG="#0B1220"
SIDE="#0D1728"
PANEL="#111F32"
FIELD="#0C1929"
BORDER="#273C53"
TEXT="#E7F1FA"
MUTED="#9BB0C7"
CYAN="#66DBF8"
BLUE="#2F8DCA"
GREEN="#70E3B3"
WARN="#FFCB81"
RED="#FF9F9F"
FONT="Segoe UI"

def style(root):
    root.configure(bg=BG)
    root.option_add("*Font",(FONT,10))
    root.option_add("*Background",BG)
    root.option_add("*Foreground",TEXT)
    root.option_add("*insertBackground",TEXT)
    s=ttk.Style(root)
    s.theme_use("clam")
    s.configure(".",background=BG,foreground=TEXT,font=(FONT,10))
    s.configure("TButton",background=PANEL,foreground=TEXT,bordercolor=BORDER,
                lightcolor=PANEL,darkcolor=PANEL,padding=(13,9),relief="flat")
    s.map("TButton",background=[("active",BORDER),("disabled",SIDE)],foreground=[("disabled",MUTED)])
    s.configure("Accent.TButton",background=CYAN,foreground=BG,bordercolor=CYAN,font=(FONT,10,"bold"))
    s.map("Accent.TButton",background=[("active","#9DE9FF"),("disabled",BORDER)])
    s.configure("Danger.TButton",foreground=RED)
    s.configure("TCheckbutton",background=BG,foreground=TEXT,padding=(0,5))
    s.map("TCheckbutton",background=[("active",BG)],indicatorcolor=[("selected",CYAN),("!selected",FIELD)])
    s.configure("TEntry",fieldbackground=FIELD,foreground=TEXT,insertcolor=TEXT,
                bordercolor=BORDER,padding=9)
    s.configure("TCombobox",fieldbackground=FIELD,background=PANEL,foreground=TEXT,
                selectbackground=FIELD,selectforeground=TEXT,padding=6)
    s.map("TCombobox",fieldbackground=[("readonly",FIELD)])
    s.configure("Treeview",background=FIELD,fieldbackground=FIELD,foreground=TEXT,
                bordercolor=BORDER,rowheight=34,font=(FONT,10))
    s.configure("Treeview.Heading",background=PANEL,foreground=MUTED,font=(FONT,10,"bold"),padding=6)
    s.map("Treeview",background=[("selected","#244C65")],foreground=[("selected",TEXT)])
    s.configure("Vertical.TScrollbar",background=BORDER,troughcolor=FIELD,bordercolor=FIELD,arrowcolor=MUTED,lightcolor=BORDER,darkcolor=BORDER)
    return s

def frame(parent,bg=BG,**kwargs):
    return tk.Frame(parent,bg=bg,**kwargs)

def label(parent,text,bg=BG,color=TEXT,size=10,weight="normal",**kwargs):
    return tk.Label(parent,text=text,bg=bg,fg=color,font=(FONT,size,weight),**kwargs)

def button(parent,text,command,accent=False,**kwargs):
    return ttk.Button(parent,text=text,command=command,style="Accent.TButton" if accent else "TButton",**kwargs)

def textbox(parent,editable=True,height=8,**kwargs):
    options=dict(bg=FIELD,fg=TEXT,insertbackground=CYAN,selectbackground="#294F6D",
              relief="flat",highlightthickness=1,highlightbackground=BORDER,
              highlightcolor=CYAN,wrap="word",padx=14,pady=12,font=(FONT,11),height=height)
    options.update(kwargs)
    t=tk.Text(parent,**options)
    if not editable: t.configure(state="disabled")
    return t

class CoreDisplay(tk.Canvas):
    """A small animated system-status indicator, with reduced-motion support."""
    def __init__(self,parent):
        super().__init__(parent,width=148,height=148,bg=PANEL,highlightthickness=0)
        self.active=False; self.angle=0; self.motion=True
        self.draw(); self.after(120,self.animate)
    def draw(self):
        self.delete("all")
        x=y=74
        for r,color in [(65,BORDER),(55,"#284C63"),(45,"#2B6982"),(34,CYAN if self.active else "#487B98")]:
            self.create_oval(x-r,y-r,x+r,y+r,outline=color,width=1)
        for i in range(24):
            a=2*pi*i/24
            self.create_line(x+cos(a)*59,y+sin(a)*59,x+cos(a)*65,y+sin(a)*65,fill=BLUE if i%3==0 else BORDER,width=2)
        self.create_arc(10,10,138,138,start=self.angle,extent=65,style="arc",outline=CYAN,width=3)
        self.create_arc(19,19,129,129,start=180-self.angle,extent=65,style="arc",outline="#4A89B2",width=2)
        self.create_oval(58,58,90,90,fill="#173F55",outline=CYAN,width=2)
        self.create_text(74,74,text="J",font=(FONT,19,"bold"),fill=TEXT)
    def animate(self):
        if not self.winfo_exists(): return
        if self.motion and self.active:
            self.angle=(self.angle+9)%360
            self.draw()
        self.after(120,self.animate)
    def set_active(self,active):
        if active!=self.active:
            self.active=active
            self.draw()
