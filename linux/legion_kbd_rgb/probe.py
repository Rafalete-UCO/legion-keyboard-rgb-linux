"""`legion-kbd-rgb probe`: a read-only report of the ITE controllers. Only reads sysfs; it never
opens a hidraw node, so it needs no root and no daemon."""


def feature_report_sizes(descriptor):
    """{report ID: bytes, the ID included} for the feature reports a HID report descriptor declares."""
    bits, glob, stack = {}, {"size": 0, "count": 0, "id": 0}, []
    i = 0
    while i < len(descriptor):
        prefix = descriptor[i]
        if prefix == 0xFE:  # long item: data length in the next byte
            i += 3 + int.from_bytes(descriptor[i + 1:i + 2], "little")
            continue
        length = (0, 1, 2, 4)[prefix & 3]
        value = int.from_bytes(descriptor[i + 1:i + 1 + length], "little")
        kind, tag = (prefix >> 2) & 3, prefix >> 4
        if kind == 1:  # global item
            if tag in (7, 8, 9):
                glob[{7: "size", 8: "id", 9: "count"}[tag]] = value
            elif tag == 10:  # push
                stack.append(dict(glob))
            elif tag == 11 and stack:  # pop
                glob = stack.pop()
        elif kind == 0 and tag == 11:  # Feature
            bits[glob["id"]] = bits.get(glob["id"], 0) + glob["size"] * glob["count"]
        i += 1 + length
    return {report_id: (n + 7) // 8 + (report_id != 0) for report_id, n in bits.items()}
