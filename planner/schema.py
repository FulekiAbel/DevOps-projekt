def add_common_error_responses(result, generator, request, public):
    methods = {"get", "post", "put", "patch", "delete"}
    for path, path_item in result.get("paths", {}).items():
        if not path.startswith("/api/"):
            continue
        for method, operation in path_item.items():
            if method not in methods:
                continue
            responses = operation.setdefault("responses", {})
            responses.setdefault(
                "403",
                {
                    "description": "Authentication, authorization or CSRF failure",
                    "content": {
                        "application/json": {
                            "schema": {"type": "object", "additionalProperties": {}}
                        }
                    },
                },
            )
            if "{" in path and "}" in path:
                responses.setdefault(
                    "404",
                    {
                        "description": "Resource not found for the authenticated owner",
                        "content": {
                            "application/json": {
                                "schema": {"type": "object", "additionalProperties": {}}
                            }
                        },
                    },
                )
    return result
