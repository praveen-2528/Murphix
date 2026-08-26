import os
import importlib.util

def load_modules():
    base_path = "modules"
    function_map = {}

    for file in os.listdir(base_path):
        if file.endswith(".py") and not file.startswith("__"):
            module_name = f"modules.{file[:-3]}"
            module_spec = importlib.util.find_spec(module_name)

            if module_spec is not None:
                module = importlib.import_module(module_name)
                functions = []

                for attr_name in dir(module):
                    attr = getattr(module, attr_name)
                    # Exclude dunders AND internal helpers (single underscore):
                    # only public functions become agent-callable tools.
                    if callable(attr) and not attr_name.startswith("_"):
                        function_map[attr_name] = attr
                        functions.append(attr_name)

                print(f"✅ Loaded {module_name} with {len(functions)} functions.")
            else:
                print(f"⚠️ Skipped {module_name} — not found")

    return function_map
