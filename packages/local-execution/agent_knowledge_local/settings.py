"""Local operator settings window; no network listener or host configuration rewriting."""

from .errors import KnowledgeError


class SettingsController:
    def __init__(self, service):
        service.operator()
        self.service = service

    def projects(self):
        return self.service.team_status()["spaces"]

    def load(self, space_id):
        team = self.service._required_team(space_id)
        self.service._team_write(space_id)
        policy = team.get("unattended", {"enabled": False, "revision": 0})
        return {"space_id": space_id, "goal": team["goal"], "expected": policy["revision"],
                "enabled": policy["enabled"], "revision": policy["revision"]}

    def save(self, state, enabled, reason):
        return self.service.configure_unattended(state["space_id"], enabled, state["expected"], reason)


class SettingsWindow:
    def __init__(self, root, controller, space_id=None):
        import tkinter as tk
        from tkinter import ttk
        self.root, self.controller, self.state = root, controller, None
        root.title("Agent Knowledge — MCP Settings")
        root.minsize(620, 400)
        root.columnconfigure(0, weight=1)
        frame = ttk.Frame(root, padding=24)
        frame.grid(sticky="nsew")
        frame.columnconfigure(0, weight=1)
        ttk.Label(frame, text="Local team collaboration", font=("Segoe UI", 16, "bold")).grid(sticky="w")
        ttk.Label(frame, text=f"State: {controller.service.store.location}", wraplength=570).grid(sticky="w", pady=(6, 18))
        ttk.Label(frame, text="Project").grid(sticky="w")
        self.project = tk.StringVar()
        projects = [p["space_id"] for p in controller.projects()]
        self.projects = ttk.Combobox(frame, textvariable=self.project, values=projects, state="readonly")
        self.projects.grid(sticky="ew", pady=(4, 12))
        self.projects.bind("<<ComboboxSelected>>", lambda event: self.reload())
        self.enabled = tk.BooleanVar(value=False)
        self.toggle = ttk.Checkbutton(frame, text="Allow unattended local scheduling", variable=self.enabled)
        self.toggle.grid(sticky="w", pady=(0, 8))
        ttk.Label(frame, text="Off by default. Only explicitly approved tasks, participants and budgets may run.\n"
                  "External instructions still require user approval. Switching off revokes active run permissions.",
                  wraplength=570, justify="left").grid(sticky="w", pady=(0, 14))
        ttk.Label(frame, text="Reason for this setting change").grid(sticky="w")
        self.reason = tk.StringVar()
        ttk.Entry(frame, textvariable=self.reason).grid(sticky="ew", pady=(4, 12))
        buttons = ttk.Frame(frame)
        buttons.grid(sticky="w")
        self.save_button = ttk.Button(buttons, text="Save settings", command=self.save)
        self.save_button.grid(row=0, column=0, padx=(0, 8))
        ttk.Button(buttons, text="Reload", command=self.reload).grid(row=0, column=1)
        self.status = tk.StringVar(value="Choose a configured project.")
        ttk.Label(frame, textvariable=self.status, wraplength=570, justify="left").grid(sticky="w", pady=(16, 0))
        if space_id is not None:
            self.project.set(space_id)
        elif projects:
            self.project.set(projects[0])
        self.reload()

    def reload(self):
        try:
            self.state = self.controller.load(self.project.get())
        except KnowledgeError as error:
            self.state = None
            self.enabled.set(False)
            self.toggle.state(["disabled"])
            self.save_button.state(["disabled"])
            self.status.set(str(error) + ". Initialize the project with configure_team first.")
            return
        self.toggle.state(["!disabled"])
        self.save_button.state(["!disabled"])
        self.enabled.set(self.state["enabled"])
        self.status.set(f"Consent revision: {self.state['revision']}. {self.state['goal']}\n"
                        "Saving permits scheduling; use ak-schedule create/run to start a reviewed run.")

    def save(self):
        if self.state is None:
            return
        try:
            result = self.controller.save(self.state, self.enabled.get(), self.reason.get())
        except KnowledgeError as error:
            self.status.set(str(error))
            return
        self.reload()
        self.reason.set("")
        if not result["record"]["current"]:
            self.status.set("Settings saved; Markdown update is pending. Reload team_status to retry.")


def show_settings(service, space_id=None):
    try:
        import tkinter as tk
    except ImportError as error:
        raise KnowledgeError("The settings GUI requires Python Tk support; use configure_unattended via operator CLI otherwise") from error
    try:
        root = tk.Tk()
    except tk.TclError as error:
        raise KnowledgeError("Cannot open the local display; use configure_unattended via operator CLI otherwise") from error
    SettingsWindow(root, SettingsController(service), space_id)
    root.mainloop()
