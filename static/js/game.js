const socket = io();

const roomCode = localStorage.getItem("unoo_room_code");
const nickname = localStorage.getItem("unoo_nickname") || "Игрок";

const roomCodeText = document.querySelector("#roomCodeText");
const myNickname = document.querySelector("#myNickname");
const myCards = document.querySelector("#myCards");
const discardPile = document.querySelector("#discardPile");
const drawDeck = document.querySelector("#drawDeck");
const unooButton = document.querySelector("#unooButton");
const playersLayer = document.querySelector("#playersLayer");

const toastContainer = document.querySelector("#toastContainer") || createToastContainer();
const winModal = document.querySelector("#winModal");
const winText = document.querySelector("#winText");
const backToMenuBtn = document.querySelector("#backToMenuBtn");

const rightHand = document.querySelector(".my-right-hand");

roomCodeText.textContent = roomCode || "----";
myNickname.textContent = nickname;

const slapSound = new Audio("/static/sounds/card-slap.mp3");
const unooSound = new Audio("/static/sounds/unoo-shout.mp3");

let myHand = [];
let topCard = null;
let currentPlayerId = null;
let mySocketId = null;
let lastPlayers = [];

/* --- UTILS --- */
function playSound(sound) {
    if (!sound) return;
    sound.currentTime = 0;
    sound.volume = 0.65;
    sound.play().catch(() => {});
}

function escapeHTML(text) {
    return String(text)
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}

/* --- TOASTS --- */
function createToastContainer() {
    const container = document.createElement("div");
    container.className = "toast-container";
    document.body.appendChild(container);
    return container;
}

function showToast(message, type = "info") {
    if (!toastContainer) return;

    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.textContent = message;

    toastContainer.appendChild(toast);

    setTimeout(() => {
        toast.remove();
    }, 2900);
}

/* --- WIN MODAL --- */
function showWinModal(winnerName) {
    if (!winModal || !winText) return;

    winText.textContent = `${winnerName} победил!`;
    winModal.classList.remove("hidden");
}

/* --- RENDERING --- */
function renderOtherPlayers(players) {
    if (!playersLayer) return;

    const otherPlayers = players.filter(player => player.id !== mySocketId);
    const positions = ["top", "left", "right"];

    playersLayer.innerHTML = "";

    otherPlayers.slice(0, 3).forEach((player, index) => {
        const position = positions[index];
        const isCurrentTurn = player.id === currentPlayerId;

        const slot = document.createElement("div");
        slot.className = `player-slot ${position} ${isCurrentTurn ? "current-turn" : ""}`;
        slot.dataset.playerId = player.id;

        slot.innerHTML = `
            <div class="player-name">${escapeHTML(player.nickname)}</div>
            <div class="opponent-zone">
                <div class="cartoon-hand"></div>
                <div class="mini-card-stack">${player.cardCount}</div>
                <div class="cartoon-hand"></div>
            </div>
        `;

        playersLayer.appendChild(slot);
    });
}

function renderHand(cards) {
    myCards.innerHTML = "";

    cards.forEach((card) => {
        const cardElement = document.createElement("button");

        cardElement.className = "game-card";
        cardElement.title = card.name;
        cardElement.dataset.cardId = card.id;
        cardElement.style.backgroundImage = `url("${card.texture}")`;

        cardElement.addEventListener("click", () => {
            playCardWithHandAnimation(cardElement, card);
        });

        myCards.appendChild(cardElement);
    });
}

function renderTopCard(card) {
    if (!card) return;

    discardPile.style.backgroundImage = `url("${card.texture}")`;
    discardPile.style.border = "none";
}

function updateMyTurnVisual() {
    const isMyTurn = mySocketId && currentPlayerId === mySocketId;

    document.body.classList.toggle("my-turn", isMyTurn);
    myNickname.classList.toggle("current-turn-name", isMyTurn);
}

/* --- CARD ANIMATION --- */
function playCardWithHandAnimation(cardElement, card) {
    if (cardElement.classList.contains("playing")) return;

    cardElement.classList.add("playing");

    const cardRect = cardElement.getBoundingClientRect();
    const discardRect = discardPile.getBoundingClientRect();
    const handRect = rightHand.getBoundingClientRect();

    const flyingCard = document.createElement("div");
    flyingCard.className = "flying-card";
    flyingCard.style.backgroundImage = `url("${card.texture}")`;
    flyingCard.style.left = `${cardRect.left}px`;
    flyingCard.style.top = `${cardRect.top}px`;
    flyingCard.style.width = `${cardRect.width}px`;
    flyingCard.style.height = `${cardRect.height}px`;

    const flyingHand = rightHand.cloneNode(true);
    flyingHand.className = "cartoon-hand flying-hand";
    flyingHand.style.left = `${handRect.left}px`;
    flyingHand.style.top = `${handRect.top}px`;

    document.body.appendChild(flyingCard);
    document.body.appendChild(flyingHand);

    rightHand.style.visibility = "hidden";
    cardElement.style.visibility = "hidden";

    const cardCenterX = cardRect.left + cardRect.width / 2;
    const cardCenterY = cardRect.top + cardRect.height / 2;

    const discardCenterX = discardRect.left + discardRect.width / 2;
    const discardCenterY = discardRect.top + discardRect.height / 2;

    requestAnimationFrame(() => {
        flyingHand.style.left = `${cardCenterX - 22}px`;
        flyingHand.style.top = `${cardCenterY - 16}px`;
        flyingHand.style.transform = "rotate(-18deg) scale(1.08)";
    });

    setTimeout(() => {
        flyingCard.classList.add("grabbed-card");

        flyingCard.style.left = `${discardCenterX - cardRect.width / 2}px`;
        flyingCard.style.top = `${discardCenterY - cardRect.height / 2}px`;
        flyingCard.style.transform = "rotate(7deg) scale(1.04)";

        flyingHand.style.left = `${discardCenterX + 18}px`;
        flyingHand.style.top = `${discardCenterY + 8}px`;
        flyingHand.style.transform = "rotate(-25deg) scale(1.08)";
    }, 230);

    setTimeout(() => {
        socket.emit("play_card", { cardId: card.id });

        flyingCard.remove();
        flyingHand.remove();

        rightHand.style.visibility = "visible";
        cardElement.style.visibility = "visible";
        cardElement.classList.remove("playing");
    }, 760);
}

/* --- EVENTS --- */
drawDeck.addEventListener("click", () => {
    socket.emit("draw_card", {});
});

unooButton.addEventListener("click", () => {
    playSound(unooSound);

    socket.emit("say_unoo", {});

    unooButton.classList.add("unoo-pop");
    setTimeout(() => {
        unooButton.classList.remove("unoo-pop");
    }, 500);
});

/* --- SOCKET CONNECTION --- */
socket.on("connect", () => {
    mySocketId = socket.id;

    if (roomCode) {
        socket.emit("enter_game", { roomCode, nickname });
    }
});

socket.on("game_state", (data) => {
    console.log("Состояние игры:", data);

    if (Array.isArray(data.myHand)) {
        myHand = data.myHand;
        renderHand(myHand);
    }

    if (data.topCard) {
        topCard = data.topCard;
        renderTopCard(topCard);
    }

    if (data.currentPlayerId) {
        currentPlayerId = data.currentPlayerId;
    }

    if (Array.isArray(data.players)) {
        lastPlayers = data.players;
        renderOtherPlayers(lastPlayers);
    }

    updateMyTurnVisual();
});

socket.on("card_played", (data) => {
    playSound(slapSound);
});

socket.on("invalid_move", (data) => {
    showToast(data.message || "Нельзя так ходить", "error");
    renderHand(myHand);
    renderOtherPlayers(lastPlayers);
    updateMyTurnVisual();
});

socket.on("error_message", (data) => {
    showToast(data.message || "Ошибка", "error");
});

socket.on("player_said_unoo", (data) => {
    playSound(unooSound);
    showToast(`${data.nickname} сказал UNOO!`, "success");
});

socket.on("game_over", (data) => {
    showWinModal(data.winnerName);
});

/* --- MENU BUTTON --- */
backToMenuBtn?.addEventListener("click", () => {
    window.location.href = "/";
});