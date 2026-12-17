# Подключаем графику и утилиты для выхода, геометрии, таймера поиска и случайного выбора.
import pygame
import sys
import math
import time
import random

# --- Размеры доски и окна ---
# Задаём размер доски, клеток и панели; по ним вычисляем размеры окна.
BOARD_COLS = 11
CELL_SIZE  = 62
MARGIN     = 35
SIDE_PANEL = 285
SCREEN_W   = BOARD_COLS * CELL_SIZE + MARGIN * 2 + SIDE_PANEL
SCREEN_H   = BOARD_COLS * CELL_SIZE + MARGIN * 2

# --- Типы фигур ---
# Кодируем содержимое клетки целым числом.
EMPTY    = 0
ATTACKER = 1
DEFENDER = 2
KING     = 3

# Задаём идентификаторы двух сторон.
PLAYER_ATK = "atk"
PLAYER_DEF = "def"

# --- Особые клетки ---
# Храним координаты трона и углов в порядке «строка, столбец».
THRONE  = (5, 5)
CORNERS = {(0,0), (0,10), (10,0), (10,10)}

# --- Цвета ---
# Палитра доски, панели, рамок и текста (RGB).
BG           = (11, 7, 3)
TILE_A       = (40, 24, 9)
TILE_B       = (58, 37, 14)
TILE_THRONE  = (85, 52, 13)
TILE_CORNER  = (25, 12, 5)
PANEL_BG     = (14, 9, 3)
C_GRID       = (72, 47, 16)
C_GOLD       = (200, 152, 38)
C_GOLD_FADED = (118, 90, 24)
C_COPPER     = (152, 94, 30)
C_TEXT       = (215, 188, 132)
C_TEXT_FADED = (122, 98, 54)
C_RED        = (148, 28, 18)
C_ORANGE     = (192, 85, 18)

# --- Цвета фигур ---
# Цвета заливки, обводки и деталей фигур.
ATK_FILL    = (20, 13, 7)
ATK_EDGE    = (84, 46, 15)
ATK_DETAIL  = (148, 74, 22)
DEF_FILL    = (195, 178, 140)
DEF_EDGE    = (132, 110, 66)
DEF_DETAIL  = (74, 56, 18)
KING_FILL   = (215, 178, 40)
KING_EDGE   = (154, 118, 20)
KING_SHINE  = (250, 234, 95)

# --- Цвета подсветки (RGBA) ---
# Цвета подсветки; четвёртая компонента задаёт непрозрачность.
OVL_SELECTED = (248, 208, 36, 125)
OVL_MOVE     = (52, 178, 74, 95)
OVL_CAPTURE  = (192, 30, 18, 172)

# Символы для декоративного фона.
RUNES = "ᚠᚢᚦᚨᚱᚲᚷᚹᚺᚾᛁᛃᛇᛈᛉᛊᛏᛒᛖᛗᛚᛜᛞᛟ"

# Начальная граница оценок поиска, лимиты времени и названия уровней сложности.
INF = 10**9
AI_TIME_LIMITS = {1: 0.25, 3: 0.90, 5: 1.85}
DIFFICULTY_NAMES = {1: "Easy", 3: "Medium", 5: "Hard"}



# --- Начальная расстановка ---
# Создаёт стартовую позицию: король на троне, 12 защитников и 24 нападающих.
def make_start_board():
    board = [[EMPTY] * BOARD_COLS for _ in range(BOARD_COLS)]

    board[5][5] = KING

    # Защитники занимают клетки вокруг трона.
    for r, c in [(3,5),(4,5),(5,3),(5,4),(5,6),(5,7),(6,5),(7,5),
                 (4,4),(4,6),(6,4),(6,6)]:
        board[r][c] = DEFENDER

    # С каждой стороны доски размещаем по шесть нападающих.
    for r, c in [
        (0,3),(0,4),(0,5),(0,6),(0,7),(1,5),      # верх
        (10,3),(10,4),(10,5),(10,6),(10,7),(9,5),  # низ
        (3,0),(4,0),(5,0),(6,0),(7,0),(5,1),       # лево
        (3,10),(4,10),(5,10),(6,10),(7,10),(5,9),  # право
    ]:
        board[r][c] = ATTACKER

    return board


# Проверяет, находятся ли строка и столбец в пределах доски.
def on_board(r, c):
    return 0 <= r < BOARD_COLS and 0 <= c < BOARD_COLS


# Возвращает сторону, противоположную переданной.
def other_player(player):
    return PLAYER_DEF if player == PLAYER_ATK else PLAYER_ATK


# Преобразует доску в неизменяемый ключ для кэша поиска.
def board_key(board):
    return tuple(tuple(row) for row in board)


# --- Правила перемещения ---
# Проверяет, может ли фигура остановиться на клетке: клетка пуста, а трон и углы доступны только королю.
def piece_can_stop_at(piece_type, r, c, board):
    if not on_board(r, c):
        return False
    if board[r][c] != EMPTY:
        return False
    # На троне и в углах может остановиться только король.
    if (r, c) == THRONE or (r, c) in CORNERS:
        return piece_type == KING
    return True


# Перебирает пустые клетки по четырём направлениям до края или препятствия. Запрет остановки не мешает проходу.
def raw_moves_for(board, r, c):
    """Клетки, куда фигура доходит по прямой как ладья, до проверки запрета остановки в зажиме."""
    p = board[r][c]
    if p == EMPTY:
        return []
    result = []
    for dr, dc in [(-1,0),(1,0),(0,-1),(0,1)]:
        nr, nc = r+dr, c+dc
        # Идём в выбранном направлении, пока не встретим фигуру или край доски.
        while on_board(nr, nc) and board[nr][nc] == EMPTY:
            if piece_can_stop_at(p, nr, nc, board):
                result.append((nr, nc))
            nr += dr
            nc += dc
    return result


# Возвращает допустимые клетки назначения: из достижимых исключает те, где фигура оказалась бы зажатой (или король захваченным).
def moves_for(board, r, c):
    """Допустимые клетки назначения с учётом правила: нельзя остановиться между двумя врагами."""
    p = board[r][c]
    if p == EMPTY:
        return []
    legal = []
    for tr, tc in raw_moves_for(board, r, c):
        if can_finish_move(board, r, c, tr, tc):
            legal.append((tr, tc))
    return legal


# Собирает ходы всех фигур стороны в формате «строка и столбец отправления, строка и столбец назначения».
def all_moves_for_player(board, player):
    moves = []
    for r in range(BOARD_COLS):
        for c in range(BOARD_COLS):
            p = board[r][c]
            if player == PLAYER_ATK and p == ATTACKER:
                for dest in moves_for(board, r, c):
                    moves.append((r, c, dest[0], dest[1]))
            elif player == PLAYER_DEF and p in (DEFENDER, KING):
                for dest in moves_for(board, r, c):
                    moves.append((r, c, dest[0], dest[1]))
    return moves


# --- Правила взятия ---
# Проверяет, враждебна ли клетка при взятии обычной фигуры: враг, а также пустые трон и угол. Край доски враждебным не считается, король взятию не помогает.
def square_is_hostile_to(victim_type, r, c, board):
    """
    Враждебна ли клетка (r, c) при взятии обычной фигуры?
    Фигуру берут между двумя врагами либо между врагом и пустым троном или углом.
    Край доски враждебным НЕ считается. Король не участвует во взятии.
    """
    if not on_board(r, c):
        return False
    here = board[r][c]
    if (r, c) == THRONE and here == EMPTY:
        return True
    if (r, c) in CORNERS and here == EMPTY:
        return True
    if victim_type == ATTACKER:
        return here == DEFENDER   # король не участвует во взятии
    return here == ATTACKER


# Проверяет, закрыта ли сторона короля краем доски, нападающим, пустым троном или углом.
def king_side_blocked(board, r, c):
    """Закрыта ли сторона короля: край доски, нападающий либо пустые трон или угол."""
    if not on_board(r, c):
        return True
    here = board[r][c]
    return here == ATTACKER or ((r, c) == THRONE and here == EMPTY) or ((r, c) in CORNERS and here == EMPTY)


# Проверяет вертикальную и горизонтальную пары соседей на зажим обычной фигуры.
def piece_is_sandwiched(board, r, c, piece_type):
    """True, если обычная фигура стоит между двумя враждебными сторонами."""
    if piece_type in (EMPTY, KING):
        return False
    for (dr1, dc1), (dr2, dc2) in [((-1,0),(1,0)), ((0,-1),(0,1))]:
        if square_is_hostile_to(piece_type, r+dr1, c+dc1, board) and square_is_hostile_to(piece_type, r+dr2, c+dc2, board):
            return True
    return False


# --- Применение хода ---
# Применяет ход на копии доски и снимает вражеские фигуры, зажатые ходившей фигурой. Возвращает новую доску.
def do_move(board, fr, fc, tr, tc):
    
    nb = [row[:] for row in board]
    moving = nb[fr][fc]
    nb[fr][fc] = EMPTY
    nb[tr][tc] = moving

    # Ход короля не снимает обычные фигуры.
    if moving == KING:
        return nb

    # Проверяем четыре направления от клетки назначения.
    for dr, dc in [(-1,0),(1,0),(0,-1),(0,1)]:
        mid_r, mid_c = tr+dr, tc+dc       # клетка возможной жертвы
        far_r, far_c = tr+2*dr, tc+2*dc   # клетка по другую сторону жертвы

        if not on_board(mid_r, mid_c):
            continue
        victim = nb[mid_r][mid_c]
        if victim == EMPTY:
            continue

        # Своих фигур не берём: нападающий берёт защитников и короля, защитник берёт только нападающих.
        if moving == ATTACKER and victim not in (DEFENDER, KING):
            continue
        if moving == DEFENDER and victim != ATTACKER:
            continue

        # Короля здесь не снимаем: его захват проверяет game_winner() через king_is_captured().
        if victim == KING:
            continue

        if square_is_hostile_to(victim, far_r, far_c, nb):
            nb[mid_r][mid_c] = EMPTY

    return nb


# Сравнивает число фигур до и после пробного хода для подсказок и сортировки ходов ИИ.
def captures_made_by_move(board, fr, fc, tr, tc):
    """Сколько обычных фигур исчезнет после хода; нужно для подсказок и сортировки ходов ИИ."""
    return captures_between(occupied_count(board), do_move(board, fr, fc, tr, tc))


# Считает занятые клетки, включая клетку короля.
def occupied_count(board):
    return sum(sq != EMPTY for row in board for sq in row)


# Считает снятые фигуры по уже рассчитанной позиции после хода.
def captures_between(before_count, after_board):
    return max(0, before_count - occupied_count(after_board))


# Проверяет ход целиком: клетка достижима по прямой, а остановка там допустима.
def is_legal_move(board, fr, fc, tr, tc):
    """Проверяет ход целиком: путь и допустимость остановки после взятий."""
    piece = board[fr][fc]
    if piece == EMPTY or (tr, tc) not in raw_moves_for(board, fr, fc):
        return False

    return can_finish_move(board, fr, fc, tr, tc)


# Проверяет только остановку после хода и взятий; достижимость клетки должен подтвердить вызывающий код.
def can_finish_move(board, fr, fc, tr, tc):
    piece = board[fr][fc]
    nb = do_move(board, fr, fc, tr, tc)

    # Выход короля в угол разрешён всегда (это победа); на остальных клетках король не должен оказаться захваченным.
    if piece == KING:
        if (tr, tc) in CORNERS:
            return True
        return not king_is_captured(nb, tr, tc)

    # Обычная фигура может пройти через зажим, но не может там остановиться.
    return not piece_is_sandwiched(nb, tr, tc, piece)


# Король захвачен, если закрыты все четыре соседние стороны. Закрытыми считаются нападающий, край доски и пустые трон или угол, поэтому у края хватает трёх нападающих, а у угла двух.
def king_is_captured(board, kr, kc):
    """
    Захват короля:
    - в центре поля закрыты все 4 стороны нападающими или враждебными клетками;
    - у края доски край считается закрытой стороной, хватает 3 нападающих;
    - у угла закрытыми считаются край и угол, хватает 2 нападающих.
    """
    blocked = 0
    for dr, dc in [(-1,0),(1,0),(0,-1),(0,1)]:
        if king_side_blocked(board, kr+dr, kc+dc):
            blocked += 1
    return blocked >= 4


# Ищет координаты короля или возвращает None, если его нет.
def find_king(board):
    for r in range(BOARD_COLS):
        for c in range(BOARD_COLS):
            if board[r][c] == KING:
                return (r, c)
    return None


# Отдаёт победу защитникам при выходе короля в угол, нападающим — при захвате или отсутствии короля.
def game_winner(board):
    kpos = find_king(board)
    if kpos is None:
        return PLAYER_ATK
    kr, kc = kpos
    if (kr, kc) in CORNERS:
        return PLAYER_DEF
    if king_is_captured(board, kr, kc):
        return PLAYER_ATK
    return None


# Считает фигуры обеих сторон, включая короля в число защитников.
def count_pieces(board):
    atk = 0
    dfn = 0
    for row in board:
        for sq in row:
            if sq == ATTACKER: atk += 1
            elif sq in (DEFENDER, KING): dfn += 1
    return atk, dfn


# --- Эвристическая оценка позиции ---
# Оценивает позицию для указанной стороны: учитывает исход, расстояние до угла, угрозы королю, пути отхода и число ходов и фигур.
def score_board(board, for_player):
    winner = game_winner(board)
    if winner == for_player:
        return 99999
    if winner is not None:
        return -99999

    kpos = find_king(board)
    if kpos is None:
        return 99999 if for_player == PLAYER_ATK else -99999
    kr, kc = kpos

    # Расстояние до ближайшего угла считаем как сумму разностей строк и столбцов (манхэттенское расстояние).
    to_corner = min(abs(kr-cr) + abs(kc-cc) for cr,cc in CORNERS)

    atk_count, def_count = count_pieces(board)

    # Считаем нападающих непосредственно рядом с королём.
    king_pressure = 0
    for dr, dc in [(-1,0),(1,0),(0,-1),(0,1)]:
        if on_board(kr+dr, kc+dc) and board[kr+dr][kc+dc] == ATTACKER:
            king_pressure += 1

    # Считаем нападающих в квадрате 7×7 вокруг короля (до трёх клеток по каждой оси).
    encirclement = 0
    for r in range(max(0, kr-3), min(BOARD_COLS, kr+4)):
        for c in range(max(0, kc-3), min(BOARD_COLS, kc+4)):
            if board[r][c] == ATTACKER:
                encirclement += 1

    # Считаем углы, до которых король доходит по своей строке или столбцу без фигур на пути.
    open_escapes = 0
    for cr, cc in CORNERS:
        row_match = (kr == cr)
        col_match = (kc == cc)
        if not row_match and not col_match:
            continue
        dr2 = 0 if row_match else (1 if cr > kr else -1)
        dc2 = 0 if col_match else (1 if cc > kc else -1)
        blocked = False
        r2, c2 = kr+dr2, kc+dc2
        while (r2, c2) != (cr, cc):
            if board[r2][c2] != EMPTY:
                blocked = True
                break
            r2 += dr2
            c2 += dc2
        if not blocked:
            open_escapes += 1

    # Подвижность измеряется числом допустимых ходов каждой стороны.
    mob_atk = len(all_moves_for_player(board, PLAYER_ATK))
    mob_def = len(all_moves_for_player(board, PLAYER_DEF))

    # Для каждой стороны используется свой набор весов признаков позиции.
    if for_player == PLAYER_ATK:
        return (
            to_corner       *  14
            + king_pressure *  58
            + encirclement  *  11
            - open_escapes  *  76
            + mob_atk       *   2
            + atk_count     *   9   # поощряем сохранение нападающих
            - def_count     *  17
        )
    else:
        return (
            (10-to_corner)  *  33
            - king_pressure *  66
            - encirclement  *   9
            + open_escapes  *  88
            + mob_def       *   3
            + def_count     *   7
        )


# --- Поиск хода: альфа-бета с итеративным углублением, лимитом времени, сортировкой ходов и кэшем ---
# Исключение, которым прерывается поиск при выходе за лимит времени.
class SearchTimeout(Exception):
    pass


# Оценивает исход с поправкой на оставшуюся глубину: ИИ предпочитает быструю победу и более позднее поражение.
def terminal_score(board, ai_side, depth_left=0):
    winner = game_winner(board)
    if winner == ai_side:
        return 100000 + depth_left * 250
    if winner is not None:
        return -100000 - depth_left * 250
    return score_board(board, ai_side)


# Ранжирует ход перед поиском по исходу, взятиям, приближению короля к углу, давлению на короля и близости к центру.
def move_order_score(board, mv, player, ai_side, before_count=None):
    fr, fc, tr, tc = mv
    moving = board[fr][fc]
    child = do_move(board, fr, fc, tr, tc)
    winner = game_winner(child)
    score = 0

    if winner == ai_side:
        score += 100000
    elif winner is not None:
        score -= 100000

    if before_count is None:
        before_count = occupied_count(board)
    score += captures_between(before_count, child) * 900

    # Повышаем приоритет выхода короля в угол и продвижения к нему.
    if moving == KING:
        if (tr, tc) in CORNERS:
            score += 80000
        old_d = min(abs(fr-cr) + abs(fc-cc) for cr, cc in CORNERS)
        new_d = min(abs(tr-cr) + abs(tc-cc) for cr, cc in CORNERS)
        score += (old_d - new_d) * 250

    # Для нападающих повышаем приоритет ходов ближе к королю.
    kpos = find_king(child)
    if kpos:
        kr, kc = kpos
        dist = abs(tr-kr) + abs(tc-kc)
        if player == PLAYER_ATK:
            score += max(0, 8 - dist) * 35
        else:
            score -= max(0, 5 - dist) * 10

    # При прочих равных предпочитаем клетку ближе к центру.
    score -= abs(tr-5) + abs(tc-5)
    return score


# Перемешивает ходы, затем сортирует их по убыванию приоритета, чтобы варьировать порядок равноценных ходов.
def ordered_moves(board, player, ai_side):
    moves = all_moves_for_player(board, player)
    random.shuffle(moves)  # равные по оценке ходы не должны всегда давать одну и ту же линию
    # Число фигур до хода одинаково для всех вариантов из этой позиции.
    before_count = occupied_count(board)
    moves.sort(key=lambda mv: move_order_score(board, mv, player, ai_side, before_count), reverse=True)
    return moves


# Ищет ход методом минимакса с альфа-бета-отсечением. Оценка ведётся с точки зрения ИИ, результаты узлов сохраняются в кэше.
def alpha_beta(board, depth, alpha, beta, current_player, ai_side, t_start, cutoff, stats, tt):
    if time.time() - t_start > cutoff:
        raise SearchTimeout()

    stats["nodes"] += 1
    winner = game_winner(board)
    if winner is not None or depth == 0:
        return terminal_score(board, ai_side, depth), None

    key = (board_key(board), current_player, depth, ai_side)
    cached = tt.get(key)
    if cached is not None:
        stats["tt_hits"] += 1
        return cached

    # Сначала проверяем наиболее перспективные ходы, чтобы раньше отсечь лишние ветви.
    candidate_moves = ordered_moves(board, current_player, ai_side)

    # Если ходов нет, передаём очередь; если обе стороны без ходов, оцениваем позицию без продолжения поиска.
    if not candidate_moves:
        nxt = other_player(current_player)
        if not all_moves_for_player(board, nxt):
            return score_board(board, ai_side), None
        return alpha_beta(board, max(0, depth-1), alpha, beta, nxt, ai_side, t_start, cutoff, stats, tt)

    best_mv = candidate_moves[0]
    maximizing = (current_player == ai_side)

    # ИИ повышает нижнюю границу оценки, соперник понижает верхнюю. Когда границы сходятся, остальные варианты не нужны.
    if maximizing:
        best_v = -INF
        for mv in candidate_moves:
            child = do_move(board, mv[0], mv[1], mv[2], mv[3])
            v, _ = alpha_beta(child, depth-1, alpha, beta, other_player(current_player), ai_side, t_start, cutoff, stats, tt)
            if v > best_v:
                best_v, best_mv = v, mv
            alpha = max(alpha, best_v)
            if beta <= alpha:
                stats["prunes"] += 1
                break
    else:
        best_v = INF
        for mv in candidate_moves:
            child = do_move(board, mv[0], mv[1], mv[2], mv[3])
            v, _ = alpha_beta(child, depth-1, alpha, beta, other_player(current_player), ai_side, t_start, cutoff, stats, tt)
            if v < best_v:
                best_v, best_mv = v, mv
            beta = min(beta, best_v)
            if beta <= alpha:
                stats["prunes"] += 1
                break

    result = (best_v, best_mv)
    tt[key] = result
    return result


# Выбирает запасной ход, затем увеличивает глубину и сохраняет последний завершённый результат вместе со статистикой.
def pick_ai_move(board, player, depth):
    start = time.time()
    cutoff = AI_TIME_LIMITS.get(depth, 1.0)
    legal = all_moves_for_player(board, player)
    if not legal:
        return None, "no legal moves"

    # Готовим запасной ход на случай, если поиск не завершит ни одной итерации.
    best_mv = ordered_moves(board, player, player)[0]
    best_val = score_board(do_move(board, *best_mv), player)
    reached = 0
    total = {"nodes": 0, "prunes": 0, "tt_hits": 0}
    tt = {}

    for d in range(1, depth + 1):
        stats = {"nodes": 0, "prunes": 0, "tt_hits": 0}
        try:
            val, mv = alpha_beta(board, d, -INF, INF, player, player, start, cutoff, stats, tt)
            if mv is not None:
                best_mv, best_val, reached = mv, val, d
            for k in total:
                total[k] += stats[k]
        except SearchTimeout:
            break

    elapsed = time.time() - start
    info = f"depth {reached}/{depth} | score {int(best_val)} | nodes {total['nodes']} | cuts {total['prunes']} | {elapsed:.2f}s"
    return best_mv, info


# --- Класс игры ---
# Объединяет состояние партии, отрисовку, обработку ввода и вызов ИИ.
class Game:
    # Инициализирует Pygame, окно, шрифты, фон, состояние партии и ссылки на кнопки.
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("HNEFATAFL  |  Viking Chess  |  CS361")
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        self.clock  = pygame.time.Clock()

        self.fn_big   = self.load_font(52)
        self.fn_med   = self.load_font(28)
        self.fn_norm  = self.load_font(20)
        self.fn_small = self.load_font(15)
        self.fn_xs    = self.load_font(12)

        # Создаём случайные параметры декоративных рун.
        self.rune_sprites = [
            (random.choice(RUNES), random.randint(0, SCREEN_W),
             random.randint(0, SCREEN_H), random.randint(12, 38),
             random.randint(14, 48))
            for _ in range(72)
        ]

        self.state = "menu"
        self.human = PLAYER_ATK
        self.depth = 3

        # Начальное состояние доски и временных элементов интерфейса.
        self.board      = make_start_board()
        self.turn       = PLAYER_ATK
        self.winner     = None
        self.selected   = None
        self.legal_mvs  = []
        self.move_log   = []
        self.num_moves  = 0
        self.flash_sq   = []
        self.flash_tick = 0
        self.ai_info    = "AI ready."
        self.show_coords = True
        self.show_hints  = True

        # История содержит снимки состояния перед ходами.
        self.history = []

        # Прямоугольники кнопок вычисляются при отрисовке и используются для обработки щелчков.
        self.btn_undo  = None
        self.btn_new   = None
        self.btn_menu  = None
        self.mb_atk    = None
        self.mb_def    = None
        self.start_btn = None
        self.diff_btns = {}

    # Пробует системные шрифты по списку и использует шрифт Pygame, если подходящий вариант не найден.
    def load_font(self, sz):
        for name in ["Cinzel", "Georgia", "Times New Roman",
                     "FreeSerif", "DejaVuSerif", "serif"]:
            try:
                f = pygame.font.SysFont(name, sz, bold=True)
                if f:
                    return f
            except Exception:
                pass
        return pygame.font.Font(None, sz)

    # Рисует текст по центру относительно заданной точки.
    def txt(self, msg, font, col, cx, cy):
        s = font.render(msg, True, col)
        self.screen.blit(s, s.get_rect(center=(cx, cy)))

    # Рисует текст от заданного левого верхнего угла и возвращает высоту надписи.
    def txt_left(self, msg, font, col, x, y):
        s = font.render(msg, True, col)
        self.screen.blit(s, (x, y))
        return s.get_height()

    # Рисует кнопку и подсвечивает её при наведении мыши.
    def btn(self, label, rect, border_col, fill=None):
        hover = rect.collidepoint(pygame.mouse.get_pos())
        base = fill or PANEL_BG
        if hover:
            base = tuple(min(255, int(v * 1.28) + 12) for v in base)
        pygame.draw.rect(self.screen, base, rect, border_radius=7)
        pygame.draw.rect(self.screen, border_col, rect, 3 if hover else 2, border_radius=7)
        self.txt(label, self.fn_small, C_GOLD if hover else border_col, rect.centerx, rect.centery)

    # Накладывает полупрозрачную заливку на прямоугольную область окна.
    def overlay_rect(self, x, y, w, h, rgba):
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        s.fill(rgba)
        self.screen.blit(s, (x, y))


    # --- Отрисовка доски ---
    # Рисует сетку, выделяет трон и углы, добавляет рамку и при необходимости координаты.
    def draw_board(self):
        for r in range(BOARD_COLS):
            for c in range(BOARD_COLS):
                x = MARGIN + c * CELL_SIZE
                y = MARGIN + r * CELL_SIZE

                if (r, c) in CORNERS:
                    col = TILE_CORNER
                elif (r, c) == THRONE:
                    col = TILE_THRONE
                elif (r+c) % 2 == 0:
                    col = TILE_A
                else:
                    col = TILE_B

                pygame.draw.rect(self.screen, col, (x, y, CELL_SIZE, CELL_SIZE))
                pygame.draw.rect(self.screen, C_GRID, (x, y, CELL_SIZE, CELL_SIZE), 1)

                # Углы отмечаем руной.
                if (r, c) in CORNERS:
                    sym = self.fn_small.render("᛭", True, C_GOLD)
                    self.screen.blit(sym, sym.get_rect(center=(x+CELL_SIZE//2, y+CELL_SIZE//2)))

                # Трон обозначаем крестом с окружностью.
                if (r, c) == THRONE:
                    cx2 = x + CELL_SIZE//2
                    cy2 = y + CELL_SIZE//2
                    pygame.draw.line(self.screen, C_GOLD, (cx2-12, cy2), (cx2+12, cy2), 2)
                    pygame.draw.line(self.screen, C_GOLD, (cx2, cy2-12), (cx2, cy2+12), 2)
                    pygame.draw.circle(self.screen, C_GOLD, (cx2, cy2), 4, 1)

        # Рисуем двойную рамку вокруг поля.
        bx = MARGIN - 3
        by = MARGIN - 3
        bsize = BOARD_COLS * CELL_SIZE + 6
        pygame.draw.rect(self.screen, C_GOLD, (bx, by, bsize, bsize), 2)
        pygame.draw.rect(self.screen, C_COPPER, (bx-2, by-2, bsize+4, bsize+4), 1)

        # Подписываем строки и столбцы, если включены координаты.
        if self.show_coords:
            for i in range(BOARD_COLS):
                lbl = self.fn_xs.render(str(i), True, C_TEXT_FADED)
                self.screen.blit(lbl, lbl.get_rect(center=(MARGIN + i*CELL_SIZE + CELL_SIZE//2, MARGIN-17)))
                self.screen.blit(lbl, lbl.get_rect(center=(MARGIN-18, MARGIN + i*CELL_SIZE + CELL_SIZE//2)))

    # Подсвечивает выбор, доступные ходы, взятия и выход короля; показывает затухающую подсветку снятых фигур.
    def draw_highlights(self):
        if self.selected:
            r, c = self.selected
            self.overlay_rect(MARGIN+c*CELL_SIZE, MARGIN+r*CELL_SIZE,
                               CELL_SIZE, CELL_SIZE, OVL_SELECTED)

        if self.show_hints:
            for mr, mc in self.legal_mvs:
                rgba = OVL_MOVE
                dot = (52, 178, 74)
                if self.selected:
                    sr, sc = self.selected
                    cap_count = captures_made_by_move(self.board, sr, sc, mr, mc)
                    moving = self.board[sr][sc]
                    if cap_count > 0:
                        rgba = (30, 180, 60, 160)
                        dot = (30, 220, 80)
                    elif moving == KING and (mr, mc) in CORNERS:
                        rgba = (248, 208, 36, 128)
                        dot = C_GOLD
                self.overlay_rect(MARGIN+mc*CELL_SIZE, MARGIN+mr*CELL_SIZE,
                                   CELL_SIZE, CELL_SIZE, rgba)
                cx2 = MARGIN + mc*CELL_SIZE + CELL_SIZE//2
                cy2 = MARGIN + mr*CELL_SIZE + CELL_SIZE//2
                pygame.draw.circle(self.screen, dot, (cx2, cy2), 7)

        if self.flash_tick > 0:
            alpha = int(200 * self.flash_tick / 22)
            for fr, fc in self.flash_sq:
                self.overlay_rect(MARGIN+fc*CELL_SIZE, MARGIN+fr*CELL_SIZE,
                                   CELL_SIZE, CELL_SIZE, (*C_RED, alpha))

    # Выбирает оформление по типу фигуры: корона, щит или топор.
    def draw_piece(self, r, c, piece):
        cx2 = MARGIN + c*CELL_SIZE + CELL_SIZE//2
        cy2 = MARGIN + r*CELL_SIZE + CELL_SIZE//2
        rad = CELL_SIZE//2 - 7

        if piece == KING:
            pygame.draw.circle(self.screen, KING_EDGE, (cx2, cy2), rad+2)
            pygame.draw.circle(self.screen, KING_FILL, (cx2, cy2), rad)
            # Пять лучей обозначают зубцы короны.
            for ang in [-36, -18, 0, 18, 36]:
                a = math.radians(ang - 90)
                bpx = cx2 + int((rad-11)*math.cos(a))
                bpy = cy2 + int((rad-11)*math.sin(a))
                tpx = cx2 + int((rad-3)*math.cos(a))
                tpy = cy2 + int((rad-3)*math.sin(a))
                pygame.draw.line(self.screen, KING_EDGE, (bpx, bpy), (tpx, tpy), 3)
            # В центре короны рисуем яркую вставку и букву K.
            pygame.draw.circle(self.screen, KING_SHINE, (cx2, cy2), rad//3+1)
            pygame.draw.circle(self.screen, KING_EDGE, (cx2, cy2), rad//3+1, 1)
            lbl = self.fn_xs.render("K", True, (28, 16, 3))
            self.screen.blit(lbl, lbl.get_rect(center=(cx2, cy2)))

        elif piece == DEFENDER:
            pygame.draw.circle(self.screen, DEF_EDGE, (cx2, cy2), rad+2)
            pygame.draw.circle(self.screen, DEF_FILL, (cx2, cy2), rad)
            # Крест и центральный выступ обозначают щит.
            pygame.draw.line(self.screen, DEF_DETAIL, (cx2-rad//2+2, cy2), (cx2+rad//2-2, cy2), 2)
            pygame.draw.line(self.screen, DEF_DETAIL, (cx2, cy2-rad//2+2), (cx2, cy2+rad//2-2), 2)
            pygame.draw.circle(self.screen, DEF_DETAIL, (cx2, cy2), 5)
            pygame.draw.circle(self.screen, DEF_FILL, (cx2, cy2), 3)

        elif piece == ATTACKER:
            pygame.draw.circle(self.screen, ATK_EDGE, (cx2, cy2), rad+2)
            pygame.draw.circle(self.screen, ATK_FILL, (cx2, cy2), rad)
            # Диагональные линии обозначают топор.
            off = rad//2 - 3
            pygame.draw.line(self.screen, ATK_DETAIL, (cx2-off, cy2-off), (cx2+off, cy2+off), 3)
            pygame.draw.line(self.screen, ATK_DETAIL, (cx2-off, cy2-off+5), (cx2-off+10, cy2-off), 2)

    # Обходит доску и рисует фигуры во всех занятых клетках.
    def draw_pieces(self):
        for r in range(BOARD_COLS):
            for c in range(BOARD_COLS):
                p = self.board[r][c]
                if p != EMPTY:
                    self.draw_piece(r, c, p)

    # Рисует фоновые руны с заданными положением, размером и прозрачностью.
    def draw_runes(self):
        for ch, x, y, alpha, sz in self.rune_sprites:
            f   = pygame.font.Font(None, sz)
            img = f.render(ch, True, C_GOLD_FADED)
            img.set_alpha(alpha)
            self.screen.blit(img, (x, y))

    # Рисует строки панели с одинаковым шагом и возвращает следующую координату y.
    def draw_panel_rows(self, rows, x, y, step):
        for text, color in rows:
            self.txt_left(text, self.fn_xs, color, x, y)
            y += step
        return y

    # --- Боковая панель ---
    # Выводит статус партии, счётчики, статистику ИИ, легенду, журнал, горячие клавиши и кнопки.
    def draw_panel(self):
        px = BOARD_COLS * CELL_SIZE + MARGIN * 2
        pygame.draw.rect(self.screen, PANEL_BG, (px, 0, SIDE_PANEL, SCREEN_H))
        pygame.draw.line(self.screen, C_GOLD, (px, 0), (px, SCREEN_H), 2)

        y  = 16
        cx2 = px + SIDE_PANEL//2

        self.txt("HNEFATAFL", self.fn_med, C_GOLD, cx2, y);           y += 34
        self.txt("Viking Chess", self.fn_xs, C_TEXT_FADED, cx2, y);   y += 18
        pygame.draw.line(self.screen, C_GOLD, (px+8, y), (px+SIDE_PANEL-8, y), 1); y += 12

        # Показываем, чья очередь, или объявляем победителя.
        if self.winner is None:
            human_turn = (self.turn == self.human)
            status = "YOUR TURN" if human_turn else "AI THINKING..."
            scol   = C_GOLD if human_turn else C_ORANGE
            self.txt(status, self.fn_norm, scol, cx2, y); y += 26
            side   = "Attackers" if self.turn == PLAYER_ATK else "Defenders"
            scol2  = C_RED if self.turn == PLAYER_ATK else DEF_EDGE
            self.txt(f"[ {side} ]", self.fn_small, scol2, cx2, y); y += 30
        else:
            msg = "ATTACKERS WIN!" if self.winner == PLAYER_ATK else "DEFENDERS WIN!"
            c2  = C_RED if self.winner == PLAYER_ATK else C_GOLD
            self.txt(msg, self.fn_norm, c2, cx2, y); y += 50

        pygame.draw.line(self.screen, C_GOLD, (px+8, y), (px+SIDE_PANEL-8, y), 1); y += 10

        you_s   = "Attackers" if self.human == PLAYER_ATK else "Defenders"
        atk_n, def_n = count_pieces(self.board)

        for lbl, val in [("You play:", you_s), ("Difficulty:", DIFFICULTY_NAMES.get(self.depth,"?")),
                          ("Move #:", str(self.num_moves)),
                          ("Attackers:", str(atk_n)), ("Defenders:", str(def_n))]:
            line = self.fn_xs.render(f"{lbl}  {val}", True, C_TEXT)
            self.screen.blit(line, (px+10, y)); y += 17
        y += 6

        # Показываем статистику поиска ИИ, чтобы работа альфа-бета-отсечения была видна на демонстрации.
        self.txt_left("AI SEARCH", self.fn_xs, C_GOLD, px+10, y); y += 15
        y = self.draw_panel_rows(((part, C_TEXT_FADED) for part in self.ai_info.split(" | ")[:4]), px+10, y, 14)
        y += 3

        pygame.draw.line(self.screen, C_GOLD, (px+8, y), (px+SIDE_PANEL-8, y), 1); y += 8

        # Объясняем обозначения фигур и особых клеток.
        self.txt_left("LEGEND", self.fn_xs, C_GOLD, px+10, y); y += 16
        legend = [
            ("K", "King  (escape to corner)", KING_FILL),
            ("o", "Defender", DEF_FILL),
            ("x", "Attacker", ATK_EDGE),
            ("᛭", "Corner  (hostile+escape)", C_GOLD),
            ("+", "Throne  (hostile if empty)", TILE_THRONE),
        ]
        y = self.draw_panel_rows(((f" {sym}  {desc}", col) for sym, desc, col in legend), px+10, y, 16)
        y += 6

        pygame.draw.line(self.screen, C_GOLD, (px+8, y), (px+SIDE_PANEL-8, y), 1); y += 8

        # Показываем до шести последних записей журнала.
        self.txt_left("BATTLE LOG", self.fn_xs, C_GOLD, px+10, y); y += 16
        visible = self.move_log[-6:]
        y = self.draw_panel_rows(((entry[:34], C_TEXT_FADED) for entry in visible), px+10, y, 14)

        y += 6
        self.txt_left("HOTKEYS", self.fn_xs, C_GOLD, px+10, y); y += 15
        hotkeys = ["Z undo", "N new game", "M/Esc menu", "H hints", "C coordinates"]
        y = self.draw_panel_rows(((entry, C_TEXT_FADED) for entry in hotkeys), px+10, y, 13)

        # Закрепляем кнопки у нижнего края панели.
        btn_y = SCREEN_H - 148
        self.btn_undo = pygame.Rect(px+8, btn_y,      SIDE_PANEL-16, 32)
        self.btn_new  = pygame.Rect(px+8, btn_y + 40, SIDE_PANEL-16, 32)
        self.btn_menu = pygame.Rect(px+8, btn_y + 80, SIDE_PANEL-16, 32)

        can_undo = len(self.history) > 0 and self.winner is None
        undo_col = C_COPPER if can_undo else C_TEXT_FADED
        self.btn("UNDO  [Z]",      self.btn_undo, undo_col)
        self.btn("NEW GAME  [N]",  self.btn_new,  C_GOLD)
        self.btn("MENU  [M]",      self.btn_menu, C_TEXT_FADED)


    # --- Меню ---
    # Рисует правила и кнопки выбора стороны, сложности и начала партии.
    def draw_menu(self):
        self.screen.fill(BG)
        self.draw_runes()

        cx2 = SCREEN_W // 2
        y   = 32

        self.txt("HNEFATAFL", self.fn_big, C_GOLD, cx2, y);                              y += 64
        self.txt("THE GAME OF THE VIKING KINGS", self.fn_small, C_TEXT_FADED, cx2, y);   y += 26
        pygame.draw.line(self.screen, C_GOLD, (cx2-240, y), (cx2+240, y), 2);            y += 14

        lines = [
            "An ancient Norse siege game: attack or defend.",
            "Defenders guide the King to any corner to win.",
            "Attackers must surround and capture the King.",
            "",
            "Pieces slide any distance horizontally or vertically.",
            "Capture: sandwich an enemy between two of yours.",
            "Empty throne and corners are hostile to all pieces.",
            "King is UNARMED  he cannot help capture others.",
            "King needs all 4 sides blocked to be captured.",
            "(3 near a wall, 2 near a corner.)",
        ]
        for line in lines:
            s = self.fn_small.render(line, True, C_TEXT if line else BG)
            self.screen.blit(s, s.get_rect(centerx=cx2, top=y)); y += 21
        y += 10

        pygame.draw.line(self.screen, C_GOLD, (cx2-240, y), (cx2+240, y), 1); y += 16

        self.txt("Choose Your Side", self.fn_med, C_GOLD, cx2, y); y += 36

        self.mb_atk = pygame.Rect(cx2-215, y, 195, 44)
        self.mb_def = pygame.Rect(cx2+20,  y, 195, 44)
        atk_fill = (50, 20, 8) if self.human == PLAYER_ATK else None
        def_fill = (30, 26, 16) if self.human == PLAYER_DEF else None
        self.btn("ATTACKERS (dark)",  self.mb_atk, C_RED,    atk_fill)
        self.btn("DEFENDERS (light)", self.mb_def, DEF_EDGE, def_fill)
        y += 60

        self.txt("Difficulty", self.fn_med, C_GOLD, cx2, y); y += 30
        dw = 124
        total_w = 3*dw + 2*10
        sx = cx2 - total_w//2
        self.diff_btns = {}
        for i, (v, lbl) in enumerate([(1,"EASY"),(3,"MEDIUM"),(5,"HARD")]):
            r2 = pygame.Rect(sx + i*(dw+10), y, dw, 38)
            highlight = (38, 24, 8) if self.depth == v else None
            self.btn(lbl, r2, C_GOLD if self.depth == v else C_TEXT_FADED, highlight)
            self.diff_btns[v] = r2
        y += 56

        self.start_btn = pygame.Rect(cx2-140, y, 280, 46)
        self.btn("START GAME", self.start_btn, C_GOLD, (38, 24, 8))
        y += 60

        self.txt("Attackers always move first", self.fn_xs, C_TEXT_FADED, cx2, y)

   
    # --- Экран конца партии ---
    # Рисует итоговую позицию, затем затемняет окно и показывает результат над доской.
    def draw_gameover(self):
        self.screen.fill(BG)
        self.draw_runes()
        self.draw_board()
        self.draw_pieces()
        self.draw_panel()

        # Полупрозрачный чёрный слой оставляет итоговую позицию видимой.
        veil = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        veil.fill((0, 0, 0, 145))
        self.screen.blit(veil, (0, 0))

        # Центрируем сообщение над полем, не захватывая боковую панель.
        board_cx = (BOARD_COLS * CELL_SIZE + MARGIN * 2) // 2
        cy3      = SCREEN_H // 2

        if self.winner == PLAYER_DEF:
            line1 = "THE KING ESCAPES!"
            line2 = "DEFENDERS VICTORIOUS"
            col   = C_GOLD
        else:
            line1 = "THE KING FALLS!"
            line2 = "ATTACKERS VICTORIOUS"
            col   = C_RED

        self.txt(line1, self.fn_big,  col,    board_cx, cy3 - 50)
        self.txt(line2, self.fn_med,  C_TEXT, board_cx, cy3 + 14)
        self.txt("N = new game    M = menu",
                 self.fn_small, C_TEXT_FADED, board_cx, cy3 + 60)

 
    # --- Общая отрисовка кадра ---
    # Выбирает экран по состоянию игры и выводит готовый кадр.
    def render(self):
        if self.state == "menu":
            self.draw_menu()
        elif self.state == "game":
            self.screen.fill(BG)
            self.draw_runes()
            self.draw_board()
            self.draw_highlights()
            self.draw_pieces()
            self.draw_panel()
        elif self.state == "gameover":
            self.draw_gameover()
        pygame.display.flip()


    # --- Вспомогательные методы игровой логики ---
    # Снимает выделение фигуры и очищает список её ходов.
    def clear_selection(self):
        self.selected = None
        self.legal_mvs = []

    # Сбрасывает состояние партии, сохраняет настройки игрока и отдаёт первый ход нападающим.
    def start_game(self):
        self.board     = make_start_board()
        self.turn      = PLAYER_ATK
        self.winner    = None
        self.clear_selection()
        self.move_log  = ["Battle starts - Attackers go first."]
        self.num_moves = 0
        self.flash_sq  = []
        self.flash_tick = 0
        self.ai_info    = "AI ready."
        self.history   = []
        self.state     = "game"

    # Сохраняет копии доски и журнала вместе с очередью хода, счётчиком и победителем.
    def push_history(self):
        self.history.append((
            [row[:] for row in self.board],
            self.turn,
            self.move_log[:],
            self.num_moves,
            self.winner
        ))

    # Восстанавливает сохранённое состояние и переключает экран в зависимости от наличия победителя.
    def restore_snapshot(self, snap):
        board_snap, turn_snap, log_snap, moves_snap, winner_snap = snap
        self.board     = [row[:] for row in board_snap]
        self.turn      = turn_snap
        self.move_log  = log_snap[:]
        self.num_moves = moves_snap
        self.winner    = winner_snap
        self.state     = "game" if winner_snap is None else "gameover"

    # Откатывает один ход или пару ходов, восстанавливает снимок и очищает подсветку и выбор.
    def undo_move(self):
        if not self.history:
            return

        # Если сейчас ход игрока и есть два снимка, откатываем сразу ход игрока и ответ ИИ.
        steps = 2 if (self.state in ("game", "gameover") and self.turn == self.human and len(self.history) >= 2) else 1
        snap = self.history[-steps]
        self.history = self.history[:-steps]
        self.restore_snapshot(snap)

        self.clear_selection()
        self.flash_sq   = []
        self.flash_tick = 0
        self.ai_info    = "AI ready."
        self.move_log.append("-- move undone --")

    # Сохраняет снимок, применяет ход, обновляет журнал и подсветку, проверяет победу и передаёт очередь.
    def execute_move(self, fr, fc, tr, tc, prefix=""):
        self.push_history()

        before = {(r,c) for r in range(BOARD_COLS) for c in range(BOARD_COLS)
                  if self.board[r][c] != EMPTY}

        self.board = do_move(self.board, fr, fc, tr, tc)

        # Король не удаляется при взятии: его захват определяет game_winner().
        after = {(r,c) for r in range(BOARD_COLS) for c in range(BOARD_COLS)
                 if self.board[r][c] != EMPTY}

        # Из исчезнувших занятых клеток исключаем исходную клетку перемещённой фигуры.
        taken = before - after - {(fr, fc)}

        self.flash_sq   = list(taken)
        self.flash_tick = 22
        self.clear_selection()
        self.num_moves += 1

        log_str = f"{prefix}({fr},{fc})->({tr},{tc})"
        if taken:
            log_str += f"  x{len(taken)}"
        self.move_log.append(log_str)
        if len(self.move_log) > 80:
            self.move_log.pop(0)

        w = game_winner(self.board)
        if w:
            self.winner = w
            if w == PLAYER_ATK:
                self.move_log.append("KING CAPTURED - attackers win")
            else:
                self.move_log.append("KING ESCAPED - defenders win")
            self.state  = "gameover"
            return

        self.turn = other_player(self.turn)

        if not all_moves_for_player(self.board, self.turn):
            skipped = "Attackers" if self.turn == PLAYER_ATK else "Defenders"
            self.move_log.append(f"{skipped} have no moves, skip!")
            self.turn = other_player(self.turn)


    # --- Обработчики ввода ---
    # Направляет щелчок в меню, на доску или боковую панель в зависимости от экрана и координат.
    def on_click(self, pos):
        if self.state == "menu":
            self.menu_click(pos)
        elif self.state == "game":
            split = BOARD_COLS * CELL_SIZE + MARGIN * 2
            if pos[0] >= split:
                self.panel_click(pos)
            else:
                self.board_click(pos)
        elif self.state == "gameover":
            split = BOARD_COLS * CELL_SIZE + MARGIN * 2
            if pos[0] >= split:
                self.panel_click(pos)

    # Обновляет выбор стороны или сложности либо запускает партию по нажатию кнопки.
    def menu_click(self, pos):
        if self.mb_atk and self.mb_atk.collidepoint(pos):
            self.human = PLAYER_ATK
        elif self.mb_def and self.mb_def.collidepoint(pos):
            self.human = PLAYER_DEF
        for v, rect in self.diff_btns.items():
            if rect.collidepoint(pos):
                self.depth = v
        if self.start_btn and self.start_btn.collidepoint(pos):
            self.start_game()

    # Обрабатывает кнопки отмены, новой партии и возврата в меню.
    def panel_click(self, pos):
        if self.btn_undo and self.btn_undo.collidepoint(pos):
            self.undo_move()
        elif self.btn_new and self.btn_new.collidepoint(pos):
            self.start_game()
        elif self.btn_menu and self.btn_menu.collidepoint(pos):
            self.state = "menu"

    # Переводит пиксели в координаты доски и обрабатывает выбор фигуры, ход или снятие выделения.
    def board_click(self, pos):
        if self.winner or self.turn != self.human:
            return
        c = (pos[0] - MARGIN) // CELL_SIZE
        r = (pos[1] - MARGIN) // CELL_SIZE
        if not on_board(r, c):
            self.clear_selection()
            return

        piece = self.board[r][c]

        if self.selected is None:
            self.try_select(r, c, piece)
        else:
            if (r, c) == self.selected:
                self.clear_selection()
            elif (r, c) in self.legal_mvs:
                sr, sc = self.selected
                self.execute_move(sr, sc, r, c)
            elif piece != EMPTY:
                self.try_select(r, c, piece)
            else:
                self.clear_selection()

    # Разрешает выбрать только свою фигуру и запоминает её допустимые ходы.
    def try_select(self, r, c, piece):
        owns_atk = self.human == PLAYER_ATK and piece == ATTACKER
        owns_def = self.human == PLAYER_DEF and piece in (DEFENDER, KING)
        if owns_atk or owns_def:
            self.selected  = (r, c)
            self.legal_mvs = moves_for(self.board, r, c)
        else:
            self.clear_selection()

    # Обрабатывает клавиши новой партии, меню, отмены, подсказок и координат.
    def on_key(self, key):
        if key == pygame.K_n:
            self.start_game()
        elif key in (pygame.K_m, pygame.K_ESCAPE):
            self.state = "menu"
        elif key == pygame.K_z:
            self.undo_move()
        elif key == pygame.K_h:
            self.show_hints = not self.show_hints
        elif key == pygame.K_c:
            self.show_coords = not self.show_coords

    # Запускает поиск в ход компьютера, применяет найденный ход или пропускает очередь.
    def do_ai_turn(self):
        if self.state != "game" or self.winner or self.turn == self.human:
            return
        side = self.turn
        mv, info = pick_ai_move(self.board, side, self.depth)
        self.ai_info = info
        if mv:
            pfx = "AI> " if side == PLAYER_ATK else "ai> "
            self.execute_move(mv[0], mv[1], mv[2], mv[3], prefix=pfx)
        else:
            self.move_log.append("AI has no moves - skipping")
            self.turn = other_player(self.turn)


    # --- Главный цикл ---
    # Ведёт цикл кадров: обрабатывает события, обновляет подсветку, запускает ИИ после паузы и рисует экран.
    def run(self):
        AI_PAUSE = 150  # пауза в мс перед ходом ИИ, чтобы игрок успел увидеть доску
        ai_wait  = 0

        while True:
            dt = self.clock.tick(60)

            # Читаем очередь событий окна, мыши и клавиатуры.
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    self.on_click(ev.pos)
                elif ev.type == pygame.KEYDOWN:
                    self.on_key(ev.key)

            if self.flash_tick > 0:
                self.flash_tick -= 1

            # Отсчитываем паузу только в активной партии и только в очередь компьютера.
            need_ai = (self.state == "game" and self.winner is None
                       and self.turn != self.human)
            if need_ai:
                ai_wait += dt
                if ai_wait >= AI_PAUSE:
                    ai_wait = 0
                    self.do_ai_turn()
            else:
                ai_wait = 0

            self.render()


# Запускаем игру только при непосредственном запуске файла.
if __name__ == "__main__":
    Game().run()
