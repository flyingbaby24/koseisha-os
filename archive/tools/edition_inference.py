"""Bound structured local responses to the requested segment IDs."""

import editions as ed


def keyed(model, instruction, request, field, item_schema, *, output, context=8192):
    items = request[field]
    keys = list(items)
    schema = ed.shape({k: item_schema for k in keys})
    try:
        answer = ed.infer(
            model, instruction, request, schema, context=context, output=output
        )
    except ValueError as exc:
        if str(exc) != "Model output reached its token limit" or len(keys) < 2:
            raise
        middle = len(keys) // 2
        result = {}
        for group in (keys[:middle], keys[middle:]):
            smaller = dict(request)
            smaller[field] = {k: items[k] for k in group}
            if "repair_only_these_defects" in request:
                smaller["repair_only_these_defects"] = {
                    k: request["repair_only_these_defects"][k] for k in group
                }
            result.update(
                keyed(
                    model,
                    instruction,
                    smaller,
                    field,
                    item_schema,
                    output=output,
                    context=context,
                )
            )
        return result
    if set(answer) != set(items):
        raise ValueError("Response IDs do not match source IDs")
    return answer
