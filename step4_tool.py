def calculate_time(total, break_minutes, subjects):
    """Return whole minutes per subject and any extra minutes."""
    if subjects < 1:
        raise ValueError("Enter at least one subject.")
    if break_minutes < 0 or total - break_minutes < subjects:
        raise ValueError("Allow at least one minute per subject after the break.")

    available = total - break_minutes
    minutes, extra = divmod(available, subjects)
    return {"minutes_each": minutes, "extra_minutes": extra}


if __name__ == "__main__":
    try:
        total = int(input("Total minutes: "))
        break_minutes = int(input("Break minutes: "))
        subjects = int(input("Number of subjects: "))
        result = calculate_time(total, break_minutes, subjects)
        print("Minutes per subject:", result["minutes_each"])
        print("Extra minutes:", result["extra_minutes"])
    except ValueError as error:
        print("Check your input:", error)
