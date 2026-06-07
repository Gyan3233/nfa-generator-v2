APPROVAL_MATRIX = [

{
 "min":0,
 "max":500000,
 "roles":["Manager"]
},

{
 "min":500000,
 "max":1000000,
 "roles":["Manager","Director"]
},

{
 "min":1000000,
 "max":999999999,
 "roles":["Manager","Director","VP"]
}

]

def determine_approvers(spend):

    for rule in APPROVAL_MATRIX:

        if rule["min"] <= spend <= rule["max"]:
            return rule["roles"]

    return []