from flask import Flask, render_template, request
from flask_socketio import SocketIO, join_room, emit
import random
import string

app = Flask(__name__)
app.config["SECRET_KEY"] = "unoo-secret"

socketio = SocketIO(app, cors_allowed_origins="*")

rooms = {}


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/game")
def game():
    return render_template("game.html")


def make_room_code():
    return "".join(random.choices(string.digits, k=4))


def clean_nickname(nickname):
    nickname = str(nickname).strip()

    if not nickname:
        return "Игрок"

    return nickname[:16]


def create_card(color, value, card_type, points):
    if color == "wild":
        texture = f"/static/cards/{value}.png"
    else:
        texture = f"/static/cards/{color}_{value}.png"

    color_names = {
        "red": "Красная",
        "yellow": "Жёлтая",
        "green": "Зелёная",
        "blue": "Синяя",
        "wild": ""
    }

    value_names = {
        "skip": "пропуск",
        "reverse": "реверс",
        "draw2": "+2",
        "wild": "Смена цвета",
        "wild_draw4": "Смена цвета +4"
    }

    if card_type == "number":
        name = f"{color_names[color]} {value}"
    elif color == "wild":
        name = value_names[value]
    else:
        name = f"{color_names[color]} {value_names[value]}"

    return {
        "id": f"{color}_{value}_{random.randint(100000, 999999)}",
        "name": name,
        "color": color,
        "value": value,
        "type": card_type,
        "points": points,
        "texture": texture
    }


def create_deck():
    deck = []
    colors = ["red", "yellow", "green", "blue"]

    for color in colors:
        deck.append(create_card(color, "0", "number", 0))

        for number in range(1, 10):
            deck.append(create_card(color, str(number), "number", number))
            deck.append(create_card(color, str(number), "number", number))

        for _ in range(2):
            deck.append(create_card(color, "skip", "action", 20))
            deck.append(create_card(color, "reverse", "action", 20))
            deck.append(create_card(color, "draw2", "action", 20))

    for _ in range(4):
        deck.append(create_card("wild", "wild", "wild", 50))
        deck.append(create_card("wild", "wild_draw4", "wild", 50))

    random.shuffle(deck)
    return deck


def find_room_by_sid(sid):
    for room_code, room in rooms.items():
        if sid in room["players"]:
            return room_code, room

    return None, None


def get_public_players(room):
    result = []

    for player_id in room["player_order"]:
        if player_id not in room["players"]:
            continue

        player = room["players"][player_id]

        result.append({
            "id": player_id,
            "nickname": player["nickname"],
            "cardCount": len(player["hand"])
        })

    return result


def get_state_for_player(room, player_id):
    current_player_id = None

    if room["player_order"]:
        current_player_id = room["player_order"][room["turn_index"]]

    return {
        "players": get_public_players(room),
        "myHand": room["players"][player_id]["hand"],
        "topCard": room["discard"][-1] if room["discard"] else None,
        "deckCount": len(room["deck"]),
        "currentPlayerId": current_player_id,
        "direction": room["direction"],
        "currentColor": room["current_color"]
    }


def send_game_state(room_code):
    room = rooms.get(room_code)

    if not room:
        return

    for player_id in list(room["players"].keys()):
        socketio.emit(
            "game_state",
            get_state_for_player(room, player_id),
            to=player_id
        )


def can_play_card(card, top_card, current_color):
    if card["type"] == "wild":
        return True

    if card["color"] == current_color:
        return True

    if top_card and card["value"] == top_card["value"]:
        return True

    return False


def has_playable_card(player, top_card, current_color):
    for card in player["hand"]:
        if can_play_card(card, top_card, current_color):
            return True

    return False


def move_to_next_turn(room, skip_count=0):
    if not room["player_order"]:
        return

    steps = 1 + skip_count
    total_players = len(room["player_order"])

    room["turn_index"] = (
        room["turn_index"] + room["direction"] * steps
    ) % total_players


def reshuffle_discard_into_deck(room):
    if len(room["discard"]) <= 1:
        return

    top_card = room["discard"].pop()
    room["deck"] = room["discard"]
    room["discard"] = [top_card]
    random.shuffle(room["deck"])


def draw_cards(room, player_id, count):
    for _ in range(count):
        if not room["deck"]:
            reshuffle_discard_into_deck(room)

        if room["deck"]:
            room["players"][player_id]["hand"].append(room["deck"].pop())


def start_game_if_possible(room_code):
    room = rooms[room_code]

    if room["started"]:
        return

    room["started"] = True
    room["deck"] = create_deck()
    room["discard"] = []
    room["direction"] = 1
    room["turn_index"] = 0
    room["current_color"] = None

    for player_id in room["players"]:
        room["players"][player_id]["hand"] = []

    for player_id in room["players"]:
        draw_cards(room, player_id, 7)

    first_card = None

    for card in room["deck"]:
        if card["type"] == "number":
            first_card = card
            break

    if first_card:
        room["deck"].remove(first_card)
    else:
        first_card = room["deck"].pop()

    room["discard"].append(first_card)
    room["current_color"] = first_card["color"]

    send_game_state(room_code)


@socketio.on("create_room")
def create_room(data):
    nickname = clean_nickname(data.get("nickname", "Игрок"))

    room_code = make_room_code()

    while room_code in rooms:
        room_code = make_room_code()

    rooms[room_code] = {
        "players": {},
        "player_order": [],
        "started": False,
        "deck": [],
        "discard": [],
        "turn_index": 0,
        "direction": 1,
        "current_color": None
    }

    emit("room_created", {
        "roomCode": room_code,
        "nickname": nickname
    })


@socketio.on("join_room_by_code")
def join_room_by_code(data):
    room_code = str(data.get("roomCode", "")).strip()
    nickname = clean_nickname(data.get("nickname", "Игрок"))

    if room_code not in rooms:
        emit("error_message", {
            "message": "Комната не найдена"
        })
        return

    emit("room_joined", {
        "roomCode": room_code,
        "nickname": nickname
    })


@socketio.on("enter_game")
def enter_game(data):
    room_code = str(data.get("roomCode", "")).strip()
    nickname = clean_nickname(data.get("nickname", "Игрок"))

    if room_code not in rooms:
        emit("error_message", {
            "message": "Комната не найдена, создай новую"
        })
        return

    room = rooms[room_code]

    join_room(room_code)

    if request.sid not in room["players"]:
        room["players"][request.sid] = {
            "id": request.sid,
            "nickname": nickname,
            "hand": [],
            "said_unoo": False
        }

        room["player_order"].append(request.sid)

        if room["started"]:
            draw_cards(room, request.sid, 7)

    if not room["started"]:
        start_game_if_possible(room_code)
    else:
        send_game_state(room_code)


@socketio.on("request_players")
def request_players(data):
    room_code = str(data.get("roomCode", "")).strip()

    if room_code in rooms:
        send_game_state(room_code)


@socketio.on("play_card")
def play_card(data):
    room_code, room = find_room_by_sid(request.sid)

    if not room:
        emit("invalid_move", {"message": "Ты не в комнате"})
        return

    if not room["started"]:
        emit("invalid_move", {"message": "Игра ещё не началась"})
        return

    current_player_id = room["player_order"][room["turn_index"]]

    if request.sid != current_player_id:
        emit("invalid_move", {"message": "Сейчас не твой ход"})
        return

    card_id = data.get("cardId")

    player = room["players"][request.sid]
    selected_card = None

    for card in player["hand"]:
        if card["id"] == card_id:
            selected_card = card
            break

    if not selected_card:
        emit("invalid_move", {"message": "Такой карты нет в руке"})
        return

    top_card = room["discard"][-1] if room["discard"] else None

    if not can_play_card(selected_card, top_card, room["current_color"]):
        emit("invalid_move", {"message": "Эту карту нельзя положить"})
        return

    player["hand"].remove(selected_card)
    room["discard"].append(selected_card)

    if selected_card["type"] == "wild":
        chosen_color = data.get("chosenColor", "red")
        room["current_color"] = chosen_color
    else:
        room["current_color"] = selected_card["color"]

    skip_count = 0

    if selected_card["value"] == "skip":
        skip_count = 1

    elif selected_card["value"] == "reverse":
        if len(room["player_order"]) == 2:
            skip_count = 1
        else:
            room["direction"] *= -1

    elif selected_card["value"] == "draw2":
        next_index = (
            room["turn_index"] + room["direction"]
        ) % len(room["player_order"])

        next_player_id = room["player_order"][next_index]
        draw_cards(room, next_player_id, 2)
        skip_count = 1

    elif selected_card["value"] == "wild_draw4":
        next_index = (
            room["turn_index"] + room["direction"]
        ) % len(room["player_order"])

        next_player_id = room["player_order"][next_index]
        draw_cards(room, next_player_id, 4)
        skip_count = 1

    if len(player["hand"]) == 0:
        socketio.emit("game_over", {
            "winnerId": request.sid,
            "winnerName": player["nickname"]
        }, to=room_code)

        send_game_state(room_code)
        return

    move_to_next_turn(room, skip_count)

    socketio.emit("card_played", {
        "playerId": request.sid,
        "card": selected_card
    }, to=room_code)

    send_game_state(room_code)


@socketio.on("draw_card")
def draw_card(data):
    room_code, room = find_room_by_sid(request.sid)

    if not room or not room["started"]:
        return

    current_player_id = room["player_order"][room["turn_index"]]

    if request.sid != current_player_id:
        emit("invalid_move", {"message": "Сейчас не твой ход"})
        return

    player = room["players"][request.sid]
    top_card = room["discard"][-1] if room["discard"] else None

    if has_playable_card(player, top_card, room["current_color"]):
        emit("invalid_move", {
            "message": "У тебя есть карта для хода, брать нельзя"
        })
        return

    draw_cards(room, request.sid, 1)
    move_to_next_turn(room)

    send_game_state(room_code)


@socketio.on("say_unoo")
def say_unoo(data):
    room_code, room = find_room_by_sid(request.sid)

    if not room:
        return

    player = room["players"].get(request.sid)

    if not player:
        return

    player["said_unoo"] = True

    emit("player_said_unoo", {
        "playerId": request.sid,
        "nickname": player["nickname"]
    }, to=room_code)


@socketio.on("disconnect")
def disconnect():
    room_code, room = find_room_by_sid(request.sid)

    if not room:
        return

    if request.sid in room["players"]:
        del room["players"][request.sid]

    if request.sid in room["player_order"]:
        removed_index = room["player_order"].index(request.sid)
        room["player_order"].remove(request.sid)

        if room["player_order"]:
            if removed_index <= room["turn_index"]:
                room["turn_index"] = max(0, room["turn_index"] - 1)

            room["turn_index"] %= len(room["player_order"])

    if len(room["players"]) == 0:
        del rooms[room_code]
        return

    send_game_state(room_code)


if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5000, debug=True)