const socket = io();

const nicknameInput = document.querySelector("#nicknameInput");
const roomCodeInput = document.querySelector("#roomCodeInput");
const createRoomBtn = document.querySelector("#createRoomBtn");
const joinRoomBtn = document.querySelector("#joinRoomBtn");
const menuMessage = document.querySelector("#menuMessage");

function getNickname() {
    const nickname = nicknameInput.value.trim();
    return nickname || "Игрок";
}

function showMessage(text) {
    menuMessage.textContent = text;
}

createRoomBtn.addEventListener("click", () => {
    const nickname = getNickname();

    socket.emit("create_room", {
        nickname: nickname
    });
});

joinRoomBtn.addEventListener("click", () => {
    const nickname = getNickname();
    const roomCode = roomCodeInput.value.trim();

    if (!roomCode) {
        showMessage("Введи код комнаты");
        return;
    }

    socket.emit("join_room_by_code", {
        nickname: nickname,
        roomCode: roomCode
    });
});

socket.on("room_created", (data) => {
    localStorage.setItem("unoo_room_code", data.roomCode);
    localStorage.setItem("unoo_nickname", data.nickname);

    window.location.href = "/game";
});

socket.on("room_joined", (data) => {
    localStorage.setItem("unoo_room_code", data.roomCode);
    localStorage.setItem("unoo_nickname", data.nickname);

    window.location.href = "/game";
});

socket.on("error_message", (data) => {
    showMessage(data.message);
});