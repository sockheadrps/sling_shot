import json
import os
import time
import threading
import signal
import sys
from queue import Queue
from pynput import keyboard
import ctypes
import win32gui
import win32process
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.prompt import Confirm

DEBOUNCE_DELAY = 0.1
key_queue = Queue()
selected_index = 0
running = True


def signal_handler(sig, frame):
    global running
    running = False
    sys.exit(0)


def get_active_application():
    try:
        hwnd = win32gui.GetForegroundWindow()
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        exe_path = ctypes.create_string_buffer(512)
        ctypes.windll.psapi.GetModuleBaseNameA(handle, None, exe_path, 512)
        ctypes.windll.kernel32.CloseHandle(handle)
        return exe_path.value.decode()
    except Exception:
        return ""


def create_key_handler(key_queue):
    ctrl_pressed = False

    def on_press(key):
        nonlocal last_press_time, ctrl_pressed
        current_time = time.time()
        if current_time - last_press_time < DEBOUNCE_DELAY:
            return False  # Allow debounced keys to pass through

        # Handle quit keys globally (work in any application)
        if hasattr(key, 'char') and key.char == 'q':
            key_queue.put("quit")
            last_press_time = current_time
            return False  # Allow quit keys to pass through
        elif key == keyboard.Key.ctrl:
            ctrl_pressed = True
            return False  # Allow ctrl to pass through
        elif hasattr(key, 'char') and key.char == 'c' and ctrl_pressed:
            key_queue.put("quit")
            last_press_time = current_time
            return False  # Allow ctrl+c to pass through

        # Handle navigation keys globally in interactive mode
        if key == keyboard.Key.up:
            key_queue.put("up")
            last_press_time = current_time
            return True  # Suppress arrow keys from reaching terminal
        elif key == keyboard.Key.down:
            key_queue.put("down")
            last_press_time = current_time
            return True  # Suppress arrow keys from reaching terminal
        elif key == keyboard.Key.left:
            key_queue.put("left")
            last_press_time = current_time
            return True  # Suppress arrow keys from reaching terminal
        elif key == keyboard.Key.right:
            key_queue.put("right")
            last_press_time = current_time
            return True  # Suppress arrow keys from reaching terminal
        elif key == keyboard.Key.enter:
            key_queue.put("enter")
            last_press_time = current_time
            return True  # Suppress enter from reaching terminal

        return True  # Allow other keys to pass through

    def on_release(key):
        nonlocal ctrl_pressed
        if key == keyboard.Key.ctrl:
            ctrl_pressed = False
        return True

    last_press_time = 0
    return on_press, on_release


def listen_for_arrow_keys(queue):
    def start():
        try:
            on_press, on_release = create_key_handler(queue)
            with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
                listener.join()
        except Exception as e:
            pass
    t = threading.Thread(target=start, daemon=True)
    t.start()


def clear():
    os.system("cls" if os.name == "nt" else "clear")


def check_for_venv(project_path):
    """Check if a virtual environment exists in the project directory"""
    venv_paths = [
        os.path.join(project_path, "venv"),
        os.path.join(project_path, ".venv"),
        os.path.join(project_path, "env"),
        os.path.join(project_path, ".env")
    ]

    for venv_path in venv_paths:
        if os.path.exists(venv_path):
            return venv_path
    return None


def draw_venv_prompt(project_name, venv_path, selection=0):
    """Draw the virtual environment activation prompt"""
    console = Console(force_terminal=True)

    # Clear the screen first
    os.system("cls" if os.name == "nt" else "clear")

    prompt_text = Text()
    prompt_text.append(f"Project: {project_name}\n\n", style="bold blue")
    prompt_text.append(
        f"Virtual environment found: {os.path.basename(venv_path)}\n\n", style="yellow")
    prompt_text.append("Activate virtual environment?\n\n", style="bold")

    # Add Yes/No selection
    if selection == 0:
        prompt_text.append("[No] ", style="bold green")
        prompt_text.append("Yes", style="dim")
    else:
        prompt_text.append("No ", style="dim")
        prompt_text.append("[Yes]", style="bold green")

    prompt_text.append(
        "\n\nUse LEFT/RIGHT arrows to select, ENTER to confirm\n", style="dim")

    panel = Panel(prompt_text, border_style="yellow",
                  title="Virtual Environment")
    console.print(panel)


def draw_menu(projects, selected_index):
    console = Console(force_terminal=True)

    # Clear the screen first
    os.system("cls" if os.name == "nt" else "clear")

    # Create the menu text
    menu_text = Text()
    menu_text.append("== Slingshot Projects ==\n\n", style="bold blue")

    for i, name in enumerate(projects):
        if i == selected_index:
            menu_text.append("-> ", style="bold green")
            menu_text.append(name, style="bold green")
        else:
            menu_text.append("  ", style="white")
            menu_text.append(name, style="white")
        menu_text.append("\n")

    menu_text.append("\nUse UP/DOWN and press Enter to select.\n")
    menu_text.append("Press 'q' or Ctrl+C to quit.", style="dim")

    # Create a panel with the menu
    panel = Panel(menu_text, border_style="blue", title="Slingshot")
    console.print(panel)


def main():
    global selected_index, running
    signal.signal(signal.SIGINT, signal_handler)

    json_path = os.path.join(os.path.dirname(
        os.path.abspath(__file__)), "slingshot_projects.json")

    if not os.path.exists(json_path):
        default_data = {
            "projects": {
                "ExampleProject": "C:\\Users\\rpski\\Documents\\ExampleProject"
            }
        }
        with open(json_path, "w") as f:
            json.dump(default_data, f, indent=2)

    try:
        with open(json_path, "r") as f:
            data = json.load(f)["projects"]
    except (json.JSONDecodeError, FileNotFoundError) as e:
        # Create default projects file silently
        # Create a default structure
        default_data = {
            "projects": {
                "slingshot": "C:\\Users\\rpski\\code25\\slingshot"
            }
        }
        with open(json_path, "w") as f:
            json.dump(default_data, f, indent=2)
        data = default_data["projects"]

    project_names = list(data.keys())
    if not project_names:
        return

    # Check if we're running in an interactive terminal
    # For PowerShell calls, we want to just return the first project immediately
    if len(sys.argv) > 1 and sys.argv[1] == "--non-interactive":
        # Non-interactive mode - just write the first project path to file
        if project_names:
            project_path = data[project_names[0]]
            with open("slingshot_output.txt", "w", encoding="utf-8") as f:
                f.write(project_path + "\n")
        return

    # Check if we're being called from PowerShell (non-interactive environment)
    if not sys.stdin.isatty():
        # Non-interactive mode - just write the first project path to file
        if project_names:
            project_path = data[project_names[0]]
            with open("slingshot_output.txt", "w", encoding="utf-8") as f:
                f.write(project_path + "\n")
        return

    # Interactive mode - use keyboard listener
    listen_for_arrow_keys(key_queue)

    draw_menu(project_names, selected_index)

    # Main menu loop
    while running:
        try:
            key = key_queue.get(timeout=0.1)
            if key == "up":
                selected_index = (selected_index - 1) % len(project_names)
                draw_menu(project_names, selected_index)
            elif key == "down":
                selected_index = (selected_index + 1) % len(project_names)
                draw_menu(project_names, selected_index)
            elif key == "enter":
                selected_project = project_names[selected_index]
                selected_path = data[selected_project]

                # Check for virtual environment
                venv_path = check_for_venv(selected_path)
                if venv_path:
                    # Show venv prompt
                    venv_selection = 0  # 0 = No, 1 = Yes
                    draw_venv_prompt(selected_project,
                                     venv_path, venv_selection)

                    # Venv prompt loop
                    while running:
                        try:
                            key = key_queue.get(timeout=0.1)
                            if key == "left":
                                venv_selection = 0
                                draw_venv_prompt(
                                    selected_project, venv_path, venv_selection)
                            elif key == "right":
                                venv_selection = 1
                                draw_venv_prompt(
                                    selected_project, venv_path, venv_selection)
                            elif key == "enter":
                                if venv_selection == 1:
                                    # Activate venv and return path
                                    # Write to output file
                                    output_content = f"{selected_path}\n{venv_path}\n"
                                    with open("slingshot_output.txt", "w", encoding="utf-8") as f:
                                        f.write(output_content)
                                    sys.exit(0)
                                else:
                                    # Just return path
                                    # Write to output file
                                    with open("slingshot_output.txt", "w", encoding="utf-8") as f:
                                        f.write(selected_path + "\n")
                                    sys.exit(0)
                            elif key == "quit":
                                sys.exit(0)
                        except Exception as e:
                            continue
                else:
                    # No venv found, just return path
                    # Write to output file
                    with open("slingshot_output.txt", "w", encoding="utf-8") as f:
                        f.write(selected_path + "\n")
                    sys.exit(0)
            elif key == "quit":
                sys.exit(0)
        except Exception as e:
            continue


if __name__ == "__main__":
    main()
