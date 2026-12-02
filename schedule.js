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
    dialog.querySelector("form").onsubmit = event => {
        event.preventDefault();
        const error = onSave(...inputs.map(input => input.value.trim()));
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
query.addEventListener("input", dirty);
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
function serialize(showPending = false) {
    return members.map(m => m.name + " | " + (showPending && !m.free && !m.slots.length ? "待填写" : m.slots.map(pair => pair.join("-")).join(" "))).join("\n");
}
let useRaw = !state.people;
if (!useRaw) {
    byId("raw").hidden = true;
    byId("bulk").hidden = false;
    byId("add").hidden = false;
    byId("add").onclick = () => editName(null);
    byId("bulk").onclick = () => ask("批量粘贴并查询", [["仅写「姓名 |」即确认该人全天有空。保存将替换当前人员。", "textarea", serialize(true)]], text => {
        if (!query.reportValidity()) return "请先取消并检查活动日期与时长。";
        raw.value = text;
        useRaw = true;
        query.requestSubmit();
    });
    showMembers();
}
query.addEventListener("submit", event => {
    if (useRaw) return;
    const missing = members.filter(m => !m.slots.length && !m.free);
    if (!members.length || missing.length) {
        event.preventDefault();
        byId("feedback").textContent = missing.length ? "请补充日程或确认全天有空：" + missing.map(m => m.name).join("、") : "请添加一位成员。";
        return;
    }
    raw.value = serialize();
});
function drawOverview(start) {
    const box = byId("overview");
    if (!box) return;
    box.replaceChildren(element("h3", "人员时间轴"));
    const legend = element("div", undefined, "legend");
    for (const [cls, text] of [["busy","忙碌"],["meeting","所选会议"],["overlap","冲突"]]) {
        const item = element("span");
        item.append(element("i", undefined, "swatch "+cls),text);
        legend.append(item);
    }
    box.append(legend);
    if (start !== null) box.append(element("small", "所选会议　"+clock(start)+"–"+clock(start+state.duration)));
    const axis = element("div", undefined, "axis");
    axis.append(element("span",clock(state.start)),element("span",clock(Math.floor((state.start+state.end)/2))),element("span",clock(state.end)));
    box.append(axis);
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
        if (start !== null) line.append(element("span", conflicts.length ? "冲突 "+conflicts.map(([a,b])=>clock(a)+"–"+clock(b)).join("、") : "可全程参加",conflicts.length ? "pending" : "muted"));
        box.append(line, track);
    }
}
const options = [...document.querySelectorAll(".option")];
function select(option) {
    for (const item of options) item.setAttribute("aria-pressed", String(item === option));
    drawOverview(option ? Number(option.dataset.first) : null);
}
for (const option of options) option.onclick = () => select(option);
if (state.people) select(options[0]);

