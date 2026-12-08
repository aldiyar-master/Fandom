fandoms = [
    {
        "name": "FNAF",
        "category": "Games",
        "members": 228
    },
    {
        "name": "Minecraft",
        "category": "Games",
        "members": 95
    },
    {
        "name": "Marvel",
        "category": "Movies",
        "members": 80
    },
    {
        "name": "Harry Potter",
        "category": "Books",
        "members": 67
    }
]

        
def show_fandoms():
    print("\n=== ALL FANDOMS ===")

    for fandom in fandoms:
        print("-------------------")
        print("Name:", fandom["name"])
        print("Category:", fandom["category"])
        print("Members:", fandom["members"])


def search_fandom():
    search = input("Enter fandom name: ").strip().lower()
    found = False

    for fandom in fandoms:
        if search in fandom["name"].lower():
            print("Fandom found:", fandom["name"])
            print("Members:", fandom["members"])
            found = True

    if not found:
        print("Fandom not found.")


while True:
    print("\n===== FANDOM =====")
    print("1. Show all fandoms")
    print("2. Search fandom")
    print("3. Count fandoms")
    print("0. Exit")

    choice = input("Choose an action: ")

    if choice == "1":
        show_fandoms()

    elif choice == "2":
        search_fandom()

    elif choice == "3":
        print("Total fandoms:", len(fandoms))


    elif choice == "0":
        print("Goodbye!")
        break

    else:
        print("Invalid choice!")
