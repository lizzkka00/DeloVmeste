document.addEventListener("DOMContentLoaded", function () {

    const cards = document.querySelectorAll(".kanban-card");
    const dropzones = document.querySelectorAll(".kanban-dropzone");

    let draggedCard = null;

    // ==================================
    // СЧЁТЧИКИ ЗАДАЧ
    // ==================================

    function updateCounters() {

        dropzones.forEach(zone => {

            const status = zone.dataset.status;

            const count = zone.querySelectorAll(
                ".kanban-card"
            ).length;

            const counter = document.querySelector(
                `[data-count="${status}"]`
            );

            if (counter) {
                counter.textContent = count;
            }

        });

    }


    // ==================================
    // УВЕДОМЛЕНИЯ
    // ==================================

    function showNotification(message, isError = false) {

        const oldNotification = document.querySelector(
            ".kanban-notification"
        );

        if (oldNotification) {
            oldNotification.remove();
        }

        const notification = document.createElement("div");

        notification.className = "kanban-notification";

        if (isError) {
            notification.classList.add("notification-error");
        }

        notification.textContent = message;

        document.body.appendChild(notification);

        setTimeout(() => {

            notification.classList.add("notification-hide");

            setTimeout(() => {
                notification.remove();
            }, 300);

        }, 2500);

    }


    // ==================================
    // НАЧАЛО ПЕРЕТАСКИВАНИЯ
    // ==================================

    cards.forEach(card => {

        card.addEventListener("dragstart", function (event) {

            draggedCard = card;

            card.classList.add("dragging");

            event.dataTransfer.effectAllowed = "move";

            event.dataTransfer.setData(
                "text/plain",
                card.dataset.taskId
            );

        });

        card.addEventListener("dragend", function () {

            card.classList.remove("dragging");

            draggedCard = null;

            dropzones.forEach(zone => {
                zone.classList.remove("drag-over");
            });

        });

    });


    // ==================================
    // РАБОТА С КОЛОНКАМИ
    // ==================================

    dropzones.forEach(zone => {

        zone.addEventListener("dragover", function (event) {

            event.preventDefault();

            event.dataTransfer.dropEffect = "move";

            zone.classList.add("drag-over");

        });


        zone.addEventListener("dragleave", function (event) {

            if (!zone.contains(event.relatedTarget)) {
                zone.classList.remove("drag-over");
            }

        });


        // ==================================
        // ОТПУСКАНИЕ КАРТОЧКИ
        // ==================================

        zone.addEventListener("drop", async function (event) {

            event.preventDefault();

            zone.classList.remove("drag-over");

            // Сохраняем ссылку на карточку,
            // чтобы dragend не мешал запросу.

            const card = draggedCard;

            if (!card) {
                return;
            }

            const taskId = card.dataset.taskId;

            const newStatus = zone.dataset.status;

            const oldZone = card.parentElement;

            if (oldZone === zone) {
                return;
            }

            const oldNextSibling = card.nextElementSibling;

            // Сразу перемещаем карточку визуально.

            zone.appendChild(card);

            updateCounters();

            try {

                // Получаем адрес API из HTML.

                const url = window.taskStatusUrlTemplate.replace(
                    "/0/status",
                    `/${taskId}/status`
                );

                // Отправляем новый статус на сервер.

                const response = await fetch(url, {

                    method: "POST",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    credentials: "same-origin",

                    body: JSON.stringify({
                        status: newStatus
                    })

                });

                const result = await response.json();

                if (!response.ok || !result.success) {

                    throw new Error(
                        result.message || "Не удалось сохранить статус"
                    );

                }

                showNotification(
                    "Задача успешно перемещена!"
                );

            } catch (error) {

                console.error("Ошибка перемещения:", error);

                // Возвращаем карточку на прежнее место.

                if (oldNextSibling && oldNextSibling.parentElement === oldZone) {

                    oldZone.insertBefore(
                        card,
                        oldNextSibling
                    );

                } else {

                    oldZone.appendChild(card);

                }

                updateCounters();

                showNotification(
                    error.message || "Ошибка сохранения задачи",
                    true
                );

            }

        });

    });


    // ==================================
    // ПЕРВИЧНАЯ ИНИЦИАЛИЗАЦИЯ
    // ==================================

    updateCounters();

});