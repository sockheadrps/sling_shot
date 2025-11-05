#!/usr/bin/env python3
"""
Add project to slingshot_projects.json
"""
import json
import sys
import os


def add_project(json_path, project_name, project_path):
    """Add a project to the JSON file"""
    try:
        # Load existing data or create new structure
        if os.path.exists(json_path):
            try:
                with open(json_path, 'r') as f:
                    data = json.load(f)
                if 'projects' not in data:
                    data = {'projects': {}}
            except:
                data = {'projects': {}}
        else:
            data = {'projects': {}}

        # Add the project
        data['projects'][project_name] = project_path

        # Save with proper formatting
        with open(json_path, 'w') as f:
            json.dump(data, f, indent=2)

        return True
    except Exception as e:
        print(f"Error adding project: {e}")
        return False


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: python add_project.py <json_path> <project_name> <project_path>")
        sys.exit(1)

    json_path = sys.argv[1]
    project_name = sys.argv[2]
    project_path = sys.argv[3]

    success = add_project(json_path, project_name, project_path)
    sys.exit(0 if success else 1)
