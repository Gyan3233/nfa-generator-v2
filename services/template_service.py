import json

def load_template(template_name):

    file_path = f"templates/{template_name}.json"

    with open(file_path, "r") as f:
        return json.load(f)