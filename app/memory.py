memory = []

def store(problem, query, success):
    memory.append({
        "problem": problem,
        "query": query,
        "success": success
    })

def retrieve(problem):
    for m in memory:
        if problem in m["problem"]:
            return m
    return None