"use strict";
const byId = id => document.getElementById(id);
const state = JSON.parse(byId("data").dataset.state);
const query = byId("query");
const raw = byId("people");
const dialog = byId("editor");
const clock = value => [Math.floor(value / 60), value % 60].map(n => String(n).padStart(2, "0")).join(":");
function element(tag, text, cls) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (cls) node.className = cls;
    return node;
}
function button(text, action, cls) {
    const node = element("button", text, cls);
    node.type = "button";
    node.onclick = action;
    return node;
}
function ask(title, fields, onSave) {
    byId("dialog-title").textContent = title;
    const entry = byId("entry");
    entry.replaceChildren();
    const inputs = fields.map(([label, type, value]) => {
        const wrap = element("label", label);
        const input = element(type === "textarea" ? "textarea" : "input");
        if (type === "textarea") input.rows = 7;
        else input.type = type;
        input.required = true;
        input.value = value;
        wrap.append(input);
        entry.append(wrap);
        return input;
    });
    byId("dialog-error").textContent = "";
    dialog.querySelector("form").onsubmit = async event => {
        event.preventDefault();
        const error = await onSave(...inputs.map(input => input.value.trim()));
        if (error) byId("dialog-error").textContent = error;
        else dialog.close();
    };
    dialog.showModal();
    inputs[0].focus();
}
byId("cancel").onclick = () => dialog.close();
const members = (state.people || []).map(([name, busy]) => ({
    name, slots: busy.map(([a,b]) => [clock(a), clock(b)]), free: busy.length === 0
}));
function dirty() {
    byId("stale").hidden = false;
    byId("results").hidden = true;
    byId("feedback").textContent = "";
}
query.querySelector(".settings").addEventListener("input", dirty);
raw.addEventListener("input", dirty);
function edited() {
    dirty();
    showMembers();
}
function editName(member) {
    ask(member ? "修改姓名" : "添加成员", [["姓名", "text", member?.name || ""]], name => {
        if (!name || /[|｜\r\n]/.test(name)) return "请填写姓名，姓名中不能含竖线。";
        if (members.some(m => m !== member && m.name === name)) return "该姓名已存在。";
        if (member) member.name = name;
        else members.push({name, slots: [], free: false});
        edited();
    });
}
function editSlot(member, index) {
    const slot = member.slots[index] || ["", ""];
    ask(member.name + " · 忙碌时段", [["开始", "time", slot[0]], ["结束（00:00 表示当天结束）", "time", slot[1] === "24:00" ? "00:00" : slot[1]]], (start, end) => {
        if (end === "00:00") end = "24:00";
        if (start >= end) return "结束时间应晚于开始时间。";
        member.slots.splice(index, index < member.slots.length ? 1 : 0, [start, end]);
        member.slots.sort((a,b) => a[0].localeCompare(b[0]));
        member.free = false;
        edited();
    });
}
function showMembers() {
    const list = byId("members");
    list.replaceChildren();
    for (const m of members) {
        const row = element("div", undefined, "member");
        const head = element("div", undefined, "person-head");
        const name = button(m.name, () => editName(m));
        name.title = "修改姓名";
        head.append(name, button("移除成员", () => {members.splice(members.indexOf(m),1); edited();}, "subtle"));
        const chips = element("div", undefined, "chips");
        m.slots.forEach(([a,b],i) => {
            const chip = element("span", undefined, "chip");
            const remove = button("×", () => {m.slots.splice(i,1); edited();});
            remove.setAttribute("aria-label", "删除 " + m.name + " " + a + " 至 " + b);
            chip.append(button(a + "–" + b, () => editSlot(m,i)), remove);
            chips.append(chip);
        });
        if (!m.slots.length) {
            chips.append(element("span", m.free ? "全天有空" : "待填写", m.free ? "muted" : "pending"));
            if (!m.free) chips.append(button("确认全天有空", () => {m.free = true; edited();}));
        }
        chips.append(button("＋ 时段", () => editSlot(m,m.slots.length)));
        row.append(head, chips);
        list.append(row);
    }
}
function serialize() {
    return members.map(member => {
        const slots = member.slots.map(pair => pair.join("-")).join(" ");
        return member.name + " | " + (member.free ? "" : slots || "待填写");
    }).join("\n");
}

function ready() {
    const missing = members.filter(m => !m.slots.length && !m.free);
    if (members.length && !missing.length) return true;
    byId("feedback").textContent = missing.length
        ? "请补充日程或确认全天有空：" + missing.map(m => m.name).join("、")
        : "请添加一位成员。";
    return false;
}

// Parse on the server first: a typo must not replace the existing members.
async function check(value) {
    const body = new URLSearchParams(new FormData(query));
    body.set("people", value);
    try {
        const response = await fetch("/", {method: "POST", body});
        if (!response.ok) return "日程未能提交，请检查内容是否过长。";
        const page = new DOMParser().parseFromString(await response.text(), "text/html");
        if (JSON.parse(page.getElementById("data").dataset.state).people) return;
        return page.querySelector("#results [role=alert]").textContent;
    } catch {
        return "无法连接本机程序，请确认终端窗口仍在运行。";
    }
}

function bulkEditor(text) {
    const prompt = "每人一行，格式为 姓名 | 09:00-10:00。只写姓名和 | 表示全天有空。保存会替换全部成员。";
    ask("预览并替换日程", [[prompt, "textarea", text]], async value => {
        if (!value) return "请填写日程。";
        if (!query.checkValidity()) return "请先取消并检查活动日期与时长。";
        const error = await check(value);
        if (error) return error;
        if (!dialog.open) return;
        raw.value = value;
        useRaw = true;
        query.requestSubmit();
    });
}

let useRaw = !state.people;
if (!useRaw) {
    byId("raw").hidden = true;
    byId("bulk").hidden = false;
    byId("add").hidden = false;
    byId("add").onclick = () => editName(null);
    byId("bulk").onclick = () => bulkEditor(serialize());
    showMembers();
}
query.addEventListener("submit", event => {
    if (useRaw) return;
    if (!ready()) return event.preventDefault();
    raw.value = serialize();
});

byId("files").hidden = false;
const upload = byId("upload");
byId("import").onclick = () => upload.click();
upload.onchange = async () => {
    const file = upload.files[0];
    if (!file) return;
    upload.value = "";
    try {
        if (file.size > 60000) throw new Error("请使用 60 KB 以内的日程文本。");
        const data = new TextDecoder("utf-8", {fatal: true}).decode(await file.arrayBuffer());
        bulkEditor(data);
    } catch (error) {
        byId("feedback").textContent = file.size > 60000 ? error.message : "请使用 UTF-8 编码的文本文件。";
    }
};
byId("export").onclick = () => {
    if (!useRaw && !ready()) return;
    const text = useRaw ? raw.value : serialize();
    const blob = new Blob([text], {type: "text/plain;charset=utf-8"});
    const link = element("a");
    link.href = URL.createObjectURL(blob);
    link.download = "CommonSlot-" + query.elements.day.value + ".txt";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 10000);
};
const shorten = byId("shorten");
if (shorten) shorten.onclick = () => {
    query.elements.duration.value = shorten.dataset.duration;
    query.requestSubmit();
};

function drawOverview(start) {
    const box = byId("overview");
    if (!box) return;
    const chart = element("div", undefined, "chart");
    const previous = box.querySelector(".chart");
    if (previous) previous.replaceWith(chart);
    else box.prepend(chart);
    const legend = element("div", undefined, "legend");
    for (const [cls, text] of [["busy","忙碌"],["meeting","所选会议"],["overlap","冲突"]]) {
        const item = element("span");
        item.append(element("i", undefined, "swatch "+cls),text);
        legend.append(item);
    }
    const heading = element("div", undefined, "heading");
    heading.append(element("h3", "人员时间轴"), legend);
    chart.append(heading);

    const axis = element("div", undefined, "axis");
    axis.append(element("span",clock(state.start)),element("span",clock(Math.floor((state.start+state.end)/2))),element("span",clock(state.end)));
    chart.append(axis);
    const length = state.end - state.start;
    function bar(track, a, b, cls) {
        a = Math.max(a,state.start);
        b = Math.min(b,state.end);
        if (b <= a) return;
        const node = element("span", undefined, "bar "+cls);
        node.style.left = (a-state.start)/length*100+"%";
        node.style.width = (b-a)/length*100+"%";
        node.title = clock(a)+"–"+clock(b);
        track.append(node);
    }
    for (const [name, busy] of state.people) {
        const track = element("div", undefined, "track");
        for (const [a,b] of busy) bar(track,a,b,"busy");
        const conflicts = [];
        if (start !== null) {
            const end = start+state.duration;
            bar(track,start,end,"meeting");
            for (const [a,b] of [...busy].sort((x,y)=>x[0]-y[0])) {
                const lo = Math.max(start,a), hi = Math.min(end,b);
                if (lo >= hi) continue;
                const last = conflicts.at(-1);
                if (last && last[1] >= lo) last[1] = Math.max(last[1],hi);
                else conflicts.push([lo,hi]);
            }
            for (const [a,b] of conflicts) bar(track,a,b,"overlap");
        }
        const line = element("div", undefined, "person-line");
        line.append(element("strong",name));
        if (start !== null) {
            const ranges = conflicts.map(([a, b]) => clock(a) + "–" + clock(b));
            const label = ranges.length ? "冲突 " + ranges.join("、") : "可全程参加";
            line.append(element("span", label, ranges.length ? "pending" : "muted"));
        }
        chart.append(line, track);
    }
}
const options = [...document.querySelectorAll(".option")];
function select(option) {
    for (const item of options) {
        item.setAttribute("aria-pressed", String(item === option));
    }
    if (!option) return drawOverview(null);
    const first = Number(option.dataset.first);
    const last = Number(option.dataset.last);
    const selected = Number(option.dataset.selected ?? first);
    const invite = element("div", undefined, "invite");
    const summary = element("div", undefined, "heading");
    const times = element("strong");
    const timeBlock = element("div");
    timeBlock.append(element("small", state.day + " · " + state.duration + " 分钟"), times);
    const notice = element("small");
    notice.setAttribute("role", "status");
    const copy = button("复制会议通知", async () => {
        const text = "小组讨论｜" + state.day + " " + times.textContent + "（" + state.duration + " 分钟）";
        try {
            await navigator.clipboard.writeText(text);
            notice.textContent = "已复制会议日期与时间";
        } catch {
            notice.textContent = "请手动复制：" + text;
        }
    });
    summary.append(timeBlock, copy);
    invite.append(summary, notice);
    function update(start) {
        option.dataset.selected = start;
        times.textContent = clock(start) + "–" + clock(start + state.duration);
        option.querySelector(".example").textContent =
            "选 " + clock(start) + " 开始，" + clock(start + state.duration) + " 结束";
        notice.textContent = "";
        drawOverview(start);
        if (!invite.isConnected) {
            byId("overview").querySelector(".invite")?.remove();
            byId("overview").append(invite);
        }
    }
    if (last > first) {
        const slider = element("input");
        slider.type = "range";
        slider.min = first;
        slider.max = last;
        slider.value = selected;
        slider.setAttribute("aria-label", "调整会议开始时间");
        slider.setAttribute("aria-valuetext", clock(selected));
        slider.oninput = () => {
            const start = Number(slider.value);
            slider.setAttribute("aria-valuetext", clock(start));
            update(start);
        };
        invite.append(slider, element("small", "拖动或用方向键调整开始时间，每次 1 分钟。"));
    }
    update(selected);
}
for (const option of options) option.onclick = () => select(option);
if (state.people) select(options[0]);
