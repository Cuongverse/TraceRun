def transpose(matrix: list[list[int]]) -> list[list[int]]:
    if not matrix:
        return []
    n = len(matrix)
    return [[matrix[j][i] for j in range(n)] for i in range(n)]
