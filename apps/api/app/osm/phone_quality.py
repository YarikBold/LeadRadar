from collections import defaultdict


def phone_quality(records, canonical_ids):
    """Count repeated numbers across organizations, never across their source rows."""
    groups = defaultdict(set)
    tagged = set()
    for record in records:
        business_id = canonical_ids[record["id"]]
        if record["has_phone"]:
            tagged.add(business_id)
        for number in record["phones"]:
            groups[number].add(business_id)
    repeated = [businesses for businesses in groups.values() if len(businesses) > 1]
    normalized = set().union(*groups.values())
    return {
        "with_phone_tag": len(tagged),
        "with_normalized_phone": len(normalized),
        "without_normalized_phone": len(tagged - normalized),
        "repeated_numbers": len(repeated),
        "organizations_with_repeated_phone": len(set().union(*repeated)),
    }
