
import tkinter as tk
from tkinter.scrolledtext import ScrolledText
import requests
import json
MY_API = "http://127.0.0.1:8080"
DNS_API = "https://dns.google/resolve"
def show_result(title, data):
    output.delete("1.0", tk.END)
    output.insert(tk.END, f"--- {title} ---\n\n")
    output.insert(
        tk.END,
        json.dumps(data, indent=4, ensure_ascii=False)
    )
def get_users():

    try:
        response = requests.get(
            f"{MY_API}/api/users",
            timeout=5
        )

        show_result(
            "MY BLACK CODE API",
            {
                "HTTP Status": response.status_code,
                "Response": response.json()
            }
        )

    except requests.RequestException as error:
        show_result("ERROR", {"message": str(error)})


def create_user():

    username = username_entry.get().strip()

    if not username:
        show_result("ERROR", {"message": "Enter a username"})
        return

    try:
        response = requests.post(
            f"{MY_API}/api/users",
            json={"username": username},
            timeout=5
        )

        show_result(
            "CREATE USER",
            {
                "HTTP Status": response.status_code,
                "Response": response.json()
            }
        )

    except requests.RequestException as error:
        show_result("ERROR", {"message": str(error)})


def dns_lookup():

    domain = domain_entry.get().strip()

    if not domain:
        show_result("ERROR", {"message": "Enter a domain"})
        return

    try:
        response = requests.get(
            DNS_API,
            params={"name": domain, "type": "A"},
            timeout=10
        )

        response.raise_for_status()
        data = response.json()

        show_result(
            "GOOGLE DNS INTELLIGENCE",
            {
                "Domain": domain,
                "DNS Status": data.get("Status"),
                "Answers": [
                    answer.get("data")
                    for answer in data.get("Answer", [])
                ]
            }
        )

    except requests.RequestException as error:
        show_result("DNS ERROR", {"message": str(error)})


root = tk.Tk()
root.title("Black Code")
root.geometry("600x550")
root.configure(bg="#111820")

title = tk.Label(
    root,
    text="BLACK CODE",
    font=("Arial", 22, "bold"),
    fg="#36c98f",
    bg="#111820"
)
title.pack(pady=15)

tk.Label(
    root,
    text="Username",
    fg="white",
    bg="#111820"
).pack()

username_entry = tk.Entry(root, width=35)
username_entry.pack(pady=5)

tk.Button(
    root,
    text="CREATE USER",
    command=create_user,
    width=25,
    bg="#176e53",
    fg="white"
).pack(pady=4)

tk.Button(
    root,
    text="FETCH USERS",
    command=get_users,
    width=25,
    bg="#176e53",
    fg="white"
).pack(pady=4)

tk.Label(
    root,
    text="Domain",
    fg="white",
    bg="#111820"
).pack(pady=(15, 0))

domain_entry = tk.Entry(root, width=35)
domain_entry.pack(pady=5)
domain_entry.insert(0, "example.com")

tk.Button(
    root,
    text="DNS LOOKUP",
    command=dns_lookup,
    width=25,
    bg="#176e53",
    fg="white"
).pack(pady=4)

tk.Label(
    root,
    text="OUTPUT",
    font=("Arial", 11, "bold"),
    fg="#36c98f",
    bg="#111820"
).pack(pady=(15, 5))

output = ScrolledText(
    root,
    width=65,
    height=13,
    bg="#080d12",
    fg="#d5e1eb",
    insertbackground="white"
)
output.pack(padx=15, pady=5, fill="both", expand=True)
root.mainloop()
