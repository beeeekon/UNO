const API = "/api";

let gameId = null;
let playerId = null;
let selectedColor = "red";
let pendingWildCard = null;
let lastDiscardCount = 0;
let lastCurrentId = null;
let toastTimer = null;
let nodesMap = {};
let tossDone = false;

const lobbyScreen = document.getElementById("lobby-screen");
const gameScreen = document.getElementById("game-screen");
const lobbyInfo = document.getElementById("lobby-info");
const toastEl = document.getElementById("toast");
const lobbyToast = document.getElementById("lobby-toast");
const tossBtn = document.getElementById("toss-btn");
const refreshBtn = document.getElementById("refresh-btn");
const finishBtn = document.getElementById("finish-btn");
const createLobbyBtn = document.getElementById("create-lobby-btn");
const deckTypeSelect = document.getElementById("deck-type");
const directionText = document.getElementById("direction-text");
const directionIndicator = document.getElementById("direction-indicator");
const nickClearBtn = document.getElementById("nick-clear-btn");

// Восстанавливаем playerId и ник при загрузке страницы
try {
    const savedId = localStorage.getItem("uno_player_id");
    if (savedId) playerId = Number(savedId);
} catch (e) {}

document.getElementById("add-player-btn").onclick = addPlayer;
document.getElementById("add-bot-btn").onclick = addBot;
document.getElementById("start-game-btn").onclick = startGame;
createLobbyBtn.onclick = createLobby;
tossBtn.onclick = coinToss;
finishBtn.onclick = finishGame;
refreshBtn.onclick = () => {
    refreshGame().then(() => showToast("Состояние обновлено"));
};
document.getElementById("draw-btn").onclick = drawCard;

if (nickClearBtn) {
    nickClearBtn.onclick = () => {
        const input = document.getElementById("nickname");
        if (input) input.value = "";
        input.focus();
    };
}

document.querySelectorAll(".wild-color").forEach(btn => {
    btn.onclick = () => chooseWildColor(btn.dataset.color);
});

document.querySelectorAll(".color-btn").forEach(btn => {
    btn.onclick = () => {
        if (btn.disabled) return;
        document.querySelectorAll(".color-btn").forEach(b => b.classList.remove("selected"));
        btn.classList.add("selected");
        selectedColor = btn.dataset.color;
    };
});

async function api(path, method = "GET", body = null) {
    const opts = { method, headers: { "Content-Type": "application/json" } };
    if (body) opts.body = JSON.stringify(body);
    const res = await fetch(API + path, opts);
    let data = {};
    try { data = await res.json(); } catch (e) {}
    if (!res.ok) {
        const msg = data.error || `Ошибка ${res.status}`;
        showToast(msg);
        showLobbyToast(msg);
        throw new Error(msg);
    }
    return data;
}

function showToast(text) {
    if (!text || !toastEl) return;
    toastEl.textContent = text;
    toastEl.classList.remove("hidden");
    requestAnimationFrame(() => toastEl.classList.add("show"));
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
        toastEl.classList.remove("show");
        setTimeout(() => toastEl.classList.add("hidden"), 300);
    }, 2200);
}

function showLobbyToast(text) {
    if (!text || !lobbyToast) return;
    lobbyToast.textContent = text;
    lobbyToast.classList.remove("hidden");
    requestAnimationFrame(() => lobbyToast.classList.add("show"));
    clearTimeout(window._lobbyToastTimer);
    window._lobbyToastTimer = setTimeout(() => {
        lobbyToast.classList.remove("show");
        setTimeout(() => lobbyToast.classList.add("hidden"), 300);
    }, 2200);
}

// ---------- Лобби ----------

async function createLobby() {
    const deckType = deckTypeSelect.value;
    try {
        const data = await api("/lobby/", "POST", { deck_type: deckType });
        gameId = data.game_id;
        playerId = null;
        try {
            localStorage.removeItem("uno_player_id");
            localStorage.removeItem("uno_nick");
        } catch (e) {}
        tossDone = false;

        document.getElementById("game-id-display").textContent = gameId;
        lobbyInfo.classList.remove("hidden");
        createLobbyBtn.classList.add("hidden");
        deckTypeSelect.disabled = true;

        selectedColor = "red";
        document.querySelectorAll(".color-btn").forEach(b => {
            b.disabled = false;
            b.classList.remove("selected");
            if (b.dataset.color === "red") b.classList.add("selected");
        });
    } catch (e) {}
}

async function addPlayer() {
    const nickname = document.getElementById("nickname").value.trim();
    if (!nickname) return showLobbyToast("Введите ник");
    try {
        const data = await api(`/lobby/${gameId}/player/`, "POST", { nickname, color: selectedColor });
        // поддерживаем разные имена поля, которые может вернуть бэкенд
        playerId = data.player_id ?? data.id ?? data.playerId ?? null;
        if (playerId == null) {
            showLobbyToast("Бэкенд не вернул player_id — проверь ответ API");
        } else {
            try {
                localStorage.setItem("uno_player_id", String(playerId));
                localStorage.setItem("uno_nick", nickname);
            } catch (e) {}
        }
        await refreshLobby();
    } catch (e) {}
}

async function addBot() {
    try {
        await api(`/lobby/${gameId}/bot/`, "POST", {});
        await refreshLobby();
    } catch (e) {}
}

async function refreshLobby() {
    const data = await api(`/game/${gameId}/`);
    const ul = document.getElementById("lobby-players");
    ul.innerHTML = "";
    for (const p of data.players) {
        const li = document.createElement("li");
        li.textContent = p.nickname;
        li.style.color = p.color;
        ul.appendChild(li);
    }
    const used = new Set(data.players.map(p => p.color));
    document.querySelectorAll(".color-btn").forEach(btn => {
        btn.disabled = used.has(btn.dataset.color);
        if (btn.disabled) btn.classList.remove("selected");
    });
    if (used.has(selectedColor)) {
        const free = document.querySelector(".color-btn:not(:disabled)");
        if (free) {
            free.classList.add("selected");
            selectedColor = free.dataset.color;
        }
    }
}

async function startGame() {
    try {
        await api(`/game/${gameId}/start/`, "POST", {});
        lobbyScreen.classList.add("hidden");
        gameScreen.classList.remove("hidden");
        lastDiscardCount = 0;
        lastCurrentId = null;
        nodesMap = {};
        tossDone = false;
        tossBtn.classList.remove("hidden");
        showToast("Бросьте жребий, чтобы определить первый ход!");
        await refreshGame();
    } catch (e) {}
}

async function coinToss() {
    try {
        await api(`/game/${gameId}/toss/`, "POST", {});
        tossBtn.classList.add("hidden");
        tossDone = true;
        showToast("Жребий брошен!");
        await refreshGame();
    } catch (e) {}
}

async function finishGame() {
    try {
        const data = await api(`/game/${gameId}/finish/`, "POST", {});
        if (data.message) showToast(data.message);
        await refreshGame();
    } catch (e) {}
}

// ---------- Игра ----------

async function refreshGame() {
    const data = await api(`/game/${gameId}/`);

    if (data.status === "playing" || data.status === "finished" || data.discard_pile.length > 0) {
        tossDone = true;
    }

    // Если playerId потерян — пробуем восстановить по сохранённому нику
    if (!playerId) {
        let myNick = null;
        try { myNick = localStorage.getItem("uno_nick"); } catch (e) {}
        if (myNick) {
            const found = data.players.find(p => p.nickname === myNick);
            if (found) {
                playerId = found.id;
                try { localStorage.setItem("uno_player_id", String(playerId)); } catch (e) {}
                console.log("playerId восстановлен по нику:", playerId);
            }
        }
    }

    if (!playerId) {
        console.warn("playerId is null — рука не будет показана. Добавь себя в лобби или восстанови localStorage.");
    }

    renderGame(data);
}

function renderGame(game) {
    document.getElementById("game-status").textContent = game.status;

    if (game.direction === 1) {
        directionText.textContent = "по часовой";
        directionIndicator.textContent = "↻";
        directionIndicator.classList.remove("reverse");
    } else {
        directionText.textContent = "против часовой";
        directionIndicator.textContent = "↺";
        directionIndicator.classList.add("reverse");
    }

    if (game.discard_pile.length > 0) tossBtn.classList.add("hidden");
    finishBtn.disabled = game.status !== "playing";

    renderCircle(game);
    renderDeckAndDiscard(game);
    renderHand(game);
}

function renderCircle(game) {
    const container = document.getElementById("players-circle");
    const svg = document.getElementById("arrows-svg");
    if (!container || !svg) return;

    const n = game.players.length;
    const cx = 280, cy = 280, r = 210;
    const queue = game.queue;
    const currentId = queue[0];
    const baseAngle = Math.PI / 2;

    const existingIds = new Set(Object.keys(nodesMap));
    const currentIds = new Set();
    const positions = [];

    // Позиции строим строго по queue — без умножения на direction,
    // чтобы не было двойного разворота.
    queue.forEach((pid, idx) => {
        const p = game.players.find(x => String(x.id) === String(pid));
        if (!p) return;
        currentIds.add(String(pid));

        const angle = baseAngle + (2 * Math.PI * idx / n);
        const x = cx + r * Math.cos(angle);
        const y = cy + r * Math.sin(angle);
        positions.push({ x, y, p, pid });

        let node = nodesMap[pid];
        if (!node) {
            node = document.createElement("div");
            node.className = "player-node";
            const name = document.createElement("div");
            name.className = "p-name";
            const cards = document.createElement("div");
            cards.className = "p-cards";
            node.appendChild(name);
            node.appendChild(cards);
            const botHand = document.createElement("div");
            botHand.className = "bot-hand";
            node.appendChild(botHand);
            container.appendChild(node);
            nodesMap[pid] = node;
        }

        node.style.left = x + "px";
        node.style.top = y + "px";
        node.classList.toggle("active", String(pid) === String(currentId));

        const nameEl = node.querySelector(".p-name");
        nameEl.textContent = p.nickname;
        nameEl.style.color = p.color;

        const cardsEl = node.querySelector(".p-cards");
        cardsEl.textContent = `карт: ${(p.hand || p.cards || []).length}`;

        const botHand = node.querySelector(".bot-hand");
        botHand.innerHTML = "";
        if (p.is_bot) {
            const shown = Math.min((p.hand || p.cards || []).length, 10);
            for (let i = 0; i < shown; i++) {
                const mc = document.createElement("div");
                mc.className = "mini-card";
                botHand.appendChild(mc);
            }
        }
    });

    for (const id of existingIds) {
        if (!currentIds.has(id)) {
            nodesMap[id].remove();
            delete nodesMap[id];
        }
    }

    svg.innerHTML = "";
    if (n < 2) return;

    const defs = document.createElementNS("http://www.w3.org/2000/svg", "defs");
    defs.innerHTML = `<marker id="arrowhead" markerWidth="10" markerHeight="7" refX="8" refY="3.5" orient="auto">
        <polygon points="0 0, 10 3.5, 0 7" fill="#6fff6f" /></marker>`;
    svg.appendChild(defs);

    // Стрелки идут в сторону direction: при 1 — от i к i+1, при -1 — от i к i-1.
    for (let i = 0; i < n; i++) {
        const a = positions[i];
        const nextIdx = game.direction === 1 ? (i + 1) % n : (i - 1 + n) % n;
        const b = positions[nextIdx];
        if (!a || !b) continue;

        const mx = (a.x + b.x) / 2;
        const my = (a.y + b.y) / 2;

        const vecX = mx - cx;
        const vecY = my - cy;
        const lenVec = Math.hypot(vecX, vecY) || 1;
        const bulge = 45;
        const ctrlX = mx + (vecX / lenVec) * bulge;
        const ctrlY = my + (vecY / lenVec) * bulge;

        const dx = b.x - a.x, dy = b.y - a.y;
        const len = Math.hypot(dx, dy);
        const ux = dx / len, uy = dy / len;
        const pad = 60;
        const sx = a.x + ux * pad;
        const sy = a.y + uy * pad;
        const ex = b.x - ux * pad;
        const ey = b.y - uy * pad;

        const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
        path.setAttribute("d", `M ${sx} ${sy} Q ${ctrlX} ${ctrlY} ${ex} ${ey}`);
        path.setAttribute("class", "arrow-path");
        path.setAttribute("marker-end", "url(#arrowhead)");
        svg.appendChild(path);
    }
}

function createCardElement(card, extraClass = "") {
    const div = document.createElement("div");
    div.className = `uno-card ${card.color} ${extraClass}`;

    const inner = document.createElement("div");
    inner.className = "inner";
    inner.textContent = cardValueLabel(card.value);
    if (card.color === "wild") inner.style.color = "#fff";

    const tl = document.createElement("div");
    tl.className = "corner tl";
    tl.textContent = cardValueLabel(card.value);

    const br = document.createElement("div");
    br.className = "corner br";
    br.textContent = cardValueLabel(card.value);

    div.appendChild(inner);
    div.appendChild(tl);
    div.appendChild(br);
    return div;
}

function cardValueLabel(value) {
    switch (value) {
        case "skip": return "⦸";
        case "reverse": return "⇄";
        case "draw2": return "+2";
        case "wild": return "★";
        case "wild_draw4": return "+4";
        default: return value;
    }
}

function renderDeckAndDiscard(game) {
    const deckStack = document.getElementById("deck-stack");
    const discardStack = document.getElementById("discard-stack");
    if (!deckStack || !discardStack) return;

    deckStack.innerHTML = "";
    for (let i = 0; i < 3; i++) {
        const back = document.createElement("div");
        back.className = "uno-card";
        back.style.position = "absolute";
        back.style.left = (i * 3) + "px";
        back.style.top = (i * 3) + "px";
        back.style.background = "#222";
        back.style.borderColor = "#fff";
        back.innerHTML = `<div class="inner" style="color:#fff;background:#333">UNO</div>`;
        deckStack.appendChild(back);
    }

    const top = game.discard_pile.length
        ? game.discard_pile[game.discard_pile.length - 1]
        : null;

    if (!top) {
        discardStack.innerHTML = "";
        return;
    }

    if (game.discard_pile.length !== lastDiscardCount) {
        lastDiscardCount = game.discard_pile.length;
        discardStack.innerHTML = "";
        const newCard = createCardElement(top);
        newCard.style.animation = "dropIn 0.35s ease";
        discardStack.appendChild(newCard);
    } else if (!discardStack.firstChild) {
        discardStack.appendChild(createCardElement(top));
    }
}

function renderHand(game) {
    const handDiv = document.getElementById("hand");
    if (!handDiv) return;
    handDiv.innerHTML = "";

    const handVisible = tossDone || game.status === "playing" || game.status === "finished";
    if (!handVisible) {
        document.getElementById("draw-btn").disabled = true;
        return;
    }

    const currentId = game.queue[0];
    const currentPlayer = game.players.find(p => String(p.id) === String(currentId));
    const me = game.players.find(p => String(p.id) === String(playerId));

    // Диагностика
    console.log("renderHand debug", {
        playerId,
        currentId,
        players: game.players.map(p => ({
            id: p.id,
            nickname: p.nickname,
            handLen: (p.hand || p.cards || []).length,
            is_bot: p.is_bot
        }))
    });

    if (!me) {
        console.warn("renderHand: playerId не найден среди игроков", {
            playerId,
            players: game.players.map(p => ({ id: p.id, nickname: p.nickname })),
        });
    }

    if (me && String(currentId) === String(playerId)) {
        const top = game.discard_pile.length
            ? game.discard_pile[game.discard_pile.length - 1]
            : null;
        const myHand = me.hand || me.cards || [];
        if (!myHand.length) {
            console.warn("renderHand: у игрока нет hand/cards", me);
        }
        for (const card of myHand) {
            const canPlay = game.status === "playing" && canPlace(card, top);
            const cardEl = createCardElement(card, canPlay ? "playable" : "disabled");
            if (canPlay) cardEl.onclick = () => onCardClick(card);
            handDiv.appendChild(cardEl);
        }
        document.getElementById("draw-btn").disabled = game.status !== "playing";
        return;
    }

    if (currentPlayer) {
        const shown = Math.min((currentPlayer.hand || currentPlayer.cards || []).length, 10);
        for (let i = 0; i < shown; i++) {
            const back = document.createElement("div");
            back.className = "uno-card";
            back.style.background = "#222";
            back.style.borderColor = "#fff";
            back.innerHTML = `<div class="inner" style="color:#fff;background:#333">UNO</div>`;
            handDiv.appendChild(back);
        }
    }
    document.getElementById("draw-btn").disabled = true;
}

function canPlace(card, top) {
    if (!top) return true;
    if (card.color === "wild") return true;
    if (card.color === top.color) return true;
    if (card.value === top.value) return true;
    return false;
}

async function onCardClick(card) {
    if (card.color === "wild") {
        pendingWildCard = card;
        document.getElementById("wild-color-picker").classList.remove("hidden");
        return;
    }
    await playCard(card, null);
}

async function chooseWildColor(color) {
    if (!pendingWildCard) return;
    await playCard(pendingWildCard, color);
    pendingWildCard = null;
    document.getElementById("wild-color-picker").classList.add("hidden");
}

async function playCard(card, chosenColor) {
    try {
        const data = await api(`/game/${gameId}/play/`, "POST", {
            player_id: playerId,
            card_color: card.color,
            card_value: card.value,
            chosen_color: chosenColor,
        });
        if (data.message) showToast(data.message);
        await refreshGame();
    } catch (e) {}
}

async function drawCard() {
    try {
        const data = await api(`/game/${gameId}/draw/`, "POST", { player_id: playerId });
        if (data.message) showToast(data.message);
        await refreshGame();
    } catch (e) {}
}