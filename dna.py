
ALLOWED = set("ATGC")
COMPLEMENT_TABLE = str.maketrans("ATGC", "TACG")


def read_dna(prompt):
    """Считывает непустую последовательность из букв A, T, G, C."""
    while True:
        sequence = "".join(input(prompt).split()).upper()

        if not sequence:
            print("Ошибка: последовательность не должна быть пустой.")
            continue

        invalid = set(sequence) - ALLOWED
        if invalid:
            symbols = ", ".join(repr(char) for char in sorted(invalid))
            print(f"Ошибка: недопустимые символы: {symbols}.")
            print("Разрешены только латинские буквы A, T, G, C.")
            continue

        return sequence


def count_nucleotides(sequence):
    """Возвращает число каждого нуклеотида в фиксированном порядке."""
    return {base: sequence.count(base) for base in "ATGC"}


def find_positions(sequence, fragment):
    """Возвращает позиции всех вхождений (с 1), включая перекрывающиеся."""
    positions = []
    start = 0
    while True:
        index = sequence.find(fragment, start)
        if index == -1:
            return positions
        positions.append(index + 1)
        start = index + 1


def main():
    dna = read_dna("Введите исходную цепь ДНК (5′ → 3′): ")

    complement = dna.translate(COMPLEMENT_TABLE)
    reverse_complement = complement[::-1]
    counts = count_nucleotides(dna)

    print(f"\nОбщее число нуклеотидов: {len(dna)}")
    print("Число каждого нуклеотида:")
    for base in "ATGC":
        print(f"  {base}: {counts[base]}")

    print("\nДве цепи в парном расположении:")
    print(f"5′-{dna}-3′")
    print(f"3′-{complement}-5′")

    print("\nКомплементарная цепь в направлении 5′ → 3′:")
    print(f"5′-{reverse_complement}-3′")

    fragment = read_dna("\nВведите искомую подпоследовательность (5′ → 3′): ")

    original_positions = find_positions(dna, fragment)
    complementary_positions = find_positions(reverse_complement, fragment)

    print("\nРезультат поиска:")

    if original_positions:
        print(
            "Найдена в исходной цепи. Позиции начала: "
            + ", ".join(map(str, original_positions))
        )

    if complementary_positions:
        print(
            "Найдена в комплементарной цепи. Позиции начала: "
            + ", ".join(map(str, complementary_positions))
        )

    if not original_positions and not complementary_positions:
        print("Подпоследовательность не найдена ни в одной цепи.")

    print(
        "\nПозиции считаются с 1 от 5′-конца соответствующей цепи "
        "в направлении 5′ → 3′."
    )


if __name__ == "__main__":
    main()
    input("\nНажмите Enter, чтобы закрыть окно...")
