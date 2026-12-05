import json


def read_contest_json():
    with open("./contests.json", "r") as file:
        return json.load(file)


def write_contest_json(contests):
    with open("./contests.json", "w") as file:
        file.write(json.dumps(contests, indent=1))
