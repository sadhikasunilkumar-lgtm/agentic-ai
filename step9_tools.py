from datetime import datetime


def get_date():
    today = datetime.now()

    return {
        "date": today.strftime("%d-%m-%Y"),
        "day": today.strftime("%A")
    }


def get_time():
    current = datetime.now()

    return {
        "time": current.strftime("%I:%M:%S %p")
    }


if __name__ == "__main__":
    print(get_date())
    print(get_time())