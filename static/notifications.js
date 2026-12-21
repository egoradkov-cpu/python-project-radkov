(() => {
    const button = document.getElementById("notification-toggle");
    const dataElement = document.getElementById("due-reminders");
    if (!button || !dataElement) return;

    const label = button.querySelector("[data-notification-label]");
    let reminders;
    try {
        reminders = JSON.parse(dataElement.textContent);
    } catch (error) {
        button.disabled = true;
        label.textContent = "Напоминания недоступны";
        return;
    }

    const storageKey = "notes-notified-deadlines";
    const memoryFallback = new Set();

    function readNotified() {
        try {
            return new Set(JSON.parse(localStorage.getItem(storageKey) || "[]"));
        } catch (error) {
            return new Set(memoryFallback);
        }
    }

    function writeNotified(notified) {
        memoryFallback.clear();
        notified.forEach((key) => memoryFallback.add(key));
        try {
            localStorage.setItem(storageKey, JSON.stringify([...notified]));
        } catch (error) {
            // Уведомления продолжат работать в текущей вкладке без постоянного хранилища.
        }
    }

    function updateButton() {
        if (!("Notification" in window)) {
            button.disabled = true;
            label.textContent = "Браузер не поддерживает напоминания";
            return;
        }
        if (Notification.permission === "granted") {
            button.disabled = true;
            label.textContent = "Напоминания включены";
        } else if (Notification.permission === "denied") {
            button.disabled = true;
            label.textContent = "Напоминания запрещены в настройках браузера";
        }
    }

    function checkReminders() {
        if (!("Notification" in window) || Notification.permission !== "granted") return;

        const now = Date.now();
        const notified = readNotified();
        let changed = false;

        reminders.forEach((reminder) => {
            const dueTime = Date.parse(reminder.due_at);
            const key = `${reminder.id}:${reminder.due_at}`;
            const overdueFor = now - dueTime;
            if (
                Number.isFinite(dueTime)
                && dueTime <= now
                && overdueFor < 24 * 60 * 60 * 1000
                && !notified.has(key)
            ) {
                const notification = new Notification("Срок выполнения заметки", {
                    body: reminder.title,
                    tag: `note-${key}`,
                });
                notification.onclick = () => {
                    window.focus();
                    window.location.href = reminder.url;
                    notification.close();
                };
                notified.add(key);
                changed = true;
            }
        });

        if (changed) writeNotified(notified);
    }

    button.addEventListener("click", async () => {
        if (!("Notification" in window)) return;
        button.disabled = true;
        try {
            await Notification.requestPermission();
            updateButton();
            checkReminders();
        } catch (error) {
            button.disabled = false;
            label.textContent = "Не удалось включить напоминания";
        }
    });

    updateButton();
    checkReminders();
    window.setInterval(checkReminders, 15000);
    document.addEventListener("visibilitychange", () => {
        if (!document.hidden) checkReminders();
    });
})();
