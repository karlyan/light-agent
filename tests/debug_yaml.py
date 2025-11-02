# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""Debug script to check YAML parsing for tibcop.yaml."""

import json
import sys

import yaml

yaml_file = "/Users/karl/tibco/git/troposphere/src/local/tibcop-agent/tibcop.yaml"

print(f"Reading YAML file: {yaml_file}\n")

try:
    with open(yaml_file, encoding="utf-8") as f:
        config_dict = yaml.safe_load(f)

    print("=" * 60)
    print("Parsed YAML structure (as JSON):")
    print("=" * 60)
    print(json.dumps(config_dict, indent=2, default=str))
    print()

    print("=" * 60)
    print("Top-level keys:")
    print("=" * 60)
    if isinstance(config_dict, dict):
        for key in config_dict.keys():
            print(f"  - {key!r}")
        print()

        print("=" * 60)
        print("Checking for 'workflows' key:")
        print("=" * 60)
        if "workflows" in config_dict:
            print("✅ 'workflows' key found!")
            print(f"Type: {type(config_dict['workflows'])}")
            print(f"Content: {config_dict['workflows']}")
        else:
            print("❌ 'workflows' key NOT found!")
            print(f"Available keys: {list(config_dict.keys())}")
    else:
        print(f"❌ Parsed config is not a dict! Type: {type(config_dict)}")
        print(f"Content: {config_dict}")

except FileNotFoundError:
    print(f"❌ Error: File not found: {yaml_file}")
    sys.exit(1)
except yaml.YAMLError as e:
    print(f"❌ YAML parsing error: {e}")
    sys.exit(1)
except Exception as e:
    print(f"❌ Unexpected error: {e}")
    import traceback

    traceback.print_exc()
    sys.exit(1)
