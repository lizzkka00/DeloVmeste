document.addEventListener("DOMContentLoaded", function () {
    const board = document.querySelector(".kanban-board");

    if (!board) {
        return;
    }

    const dropzones = document.querySelectorAll(".kanban-dropzone");

    let draggedCard = null;
    let originalParent = null;
    let originalNextSibling = null;

    // ==================================
    // ПРОВЕРКА НАСТРОЕК API
    // ==================================

    function getAuthHeaders(additionalHeaders = {}) {
        const headers = {
            "Accept": "application/json",
            ...additionalHeaders
        };

        const token = window.apiToken;

        if (token) {
            headers["Authorization"] = `Bearer ${token}`;
        }

        return headers;
    }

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

        const totalCounter = document.querySelector(
            ".task-counter strong"
        );

        if (totalCounter) {
            totalCounter.textContent =
                document.querySelectorAll(".kanban-card").length;
        }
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
    // ОБРАБОТКА ОТВЕТА API
    // ==================================

    async function parseApiResponse(response) {
        const contentType = response.headers.get("content-type") || "";

        if (!contentType.includes("application/json")) {
            throw new Error(
                `Сервер вернул неожиданный ответ (HTTP ${response.status}).`
            );
        }

        const result = await response.json();

        if (!response.ok || result.success === false) {
            throw new Error(
                result.message ||
                result.error ||
                `Ошибка сервера: ${response.status}`
            );
        }

        return result;
    }

    // ==================================
    // URL ИЗМЕНЕНИЯ СТАТУСА
    // ==================================

    function getStatusUrl(taskId) {
        if (!window.taskStatusUrlTemplate) {
            throw new Error("Не указан URL изменения статуса задачи");
        }

        return window.taskStatusUrlTemplate.replace(
            "/0/status",
            `/${taskId}/status`
        );
    }

    // ==================================
    // СОЗДАНИЕ HTML-ЭЛЕМЕНТА
    // ==================================

    function createElement(tag, className, text) {
        const element = document.createElement(tag);

        if (className) {
            element.className = className;
        }

        if (text !== undefined && text !== null) {
            element.textContent = text;
        }

        return element;
    }

    // ==================================
    // ВЛОЖЕНИЯ
    // ==================================

    function createAttachments(task) {
        const container = createElement(
            "div",
            "task-attachments"
        );

        container.appendChild(
            createElement("h5", "", "📎 Вложения")
        );

        const list = createElement("div", "attachment-list");

        if (task.attachments && task.attachments.length > 0) {
            task.attachments.forEach(attachment => {
                const link = createElement(
                    "a",
                    "attachment-link",
                    `📄 ${attachment.original_filename}`
                );

                link.href = attachment.download_url;

                list.appendChild(link);
            });
        } else {
            list.appendChild(
                createElement(
                    "p",
                    "no-attachments",
                    "Файлов пока нет"
                )
            );
        }

        container.appendChild(list);

        if (task.upload_url) {
            const form = createElement(
                "form",
                "attachment-upload-form"
            );

            form.method = "POST";
            form.enctype = "multipart/form-data";
            form.action = task.upload_url;

            const input = createElement("input");

            input.type = "file";
            input.name = "file";
            input.required = true;

            const button = createElement(
                "button",
                "",
                "Прикрепить файл"
            );

            button.type = "submit";

            form.appendChild(input);
            form.appendChild(button);

            container.appendChild(form);
        }

        return container;
    }

    // ==================================
    // КОММЕНТАРИИ
    // ==================================

    function createComments(task) {
        const container = createElement(
            "div",
            "task-comments"
        );

        container.appendChild(
            createElement("h5", "", "💬 Обсуждение")
        );

        const list = createElement("div", "comment-list");

        if (task.comments && task.comments.length > 0) {
            task.comments.forEach(comment => {
                const item = createElement(
                    "div",
                    "comment-item"
                );

                const header = createElement(
                    "div",
                    "comment-header"
                );

                header.appendChild(
                    createElement(
                        "strong",
                        "",
                        `👤 ${comment.author}`
                    )
                );

                header.appendChild(
                    createElement(
                        "span",
                        "comment-date",
                        comment.created_at
                    )
                );

                item.appendChild(header);

                item.appendChild(
                    createElement(
                        "p",
                        "comment-text",
                        comment.text
                    )
                );

                if (comment.can_delete && comment.delete_url) {
                    const deleteForm = createElement(
                        "form",
                        "comment-delete-form"
                    );

                    deleteForm.method = "POST";
                    deleteForm.action = comment.delete_url;

                    deleteForm.addEventListener("submit", function (event) {
                        if (!confirm("Удалить этот комментарий?")) {
                            event.preventDefault();
                        }
                    });

                    const deleteButton = createElement(
                        "button",
                        "comment-delete-button",
                        "Удалить"
                    );

                    deleteButton.type = "submit";

                    deleteForm.appendChild(deleteButton);
                    item.appendChild(deleteForm);
                }

                list.appendChild(item);
            });
        } else {
            list.appendChild(
                createElement(
                    "p",
                    "no-comments",
                    "Комментариев пока нет. Начните обсуждение!"
                )
            );
        }

        container.appendChild(list);

        if (task.add_comment_url) {
            const form = createElement(
                "form",
                "comment-form"
            );

            form.method = "POST";
            form.action = task.add_comment_url;

            const textarea = createElement("textarea");

            textarea.name = "text";
            textarea.placeholder = "Напишите комментарий...";
            textarea.maxLength = 2000;
            textarea.required = true;

            const button = createElement(
                "button",
                "",
                "Отправить комментарий"
            );

            button.type = "submit";

            form.appendChild(textarea);
            form.appendChild(button);

            container.appendChild(form);
        }

        return container;
    }

    // ==================================
    // СОЗДАНИЕ КАРТОЧКИ ЗАДАЧИ
    // ==================================

    function createTaskCard(task) {
        const card = createElement(
            "article",
            "kanban-card"
        );

        card.dataset.taskId = task.id;
        card.dataset.status = task.status;

        card.draggable = true;

        const cardTop = createElement(
            "div",
            "card-top"
        );

        const priorityNames = {
            high: "Высокий приоритет",
            medium: "Средний приоритет",
            low: "Низкий приоритет"
        };

        const priority = createElement(
            "span",
            `priority priority-${task.priority}`,
            priorityNames[task.priority] || "Средний приоритет"
        );

        cardTop.appendChild(priority);
        card.appendChild(cardTop);

        card.appendChild(
            createElement("h4", "", task.title)
        );

        card.appendChild(
            createElement(
                "p",
                "card-description",
                task.description || "Описание отсутствует"
            )
        );

        const footer = createElement(
            "div",
            "card-footer"
        );

        footer.appendChild(
            createElement(
                "span",
                "card-assignee",
                `👤 ${task.assignee || "Не назначен"}`
            )
        );

        card.appendChild(footer);

        let deadlineText = "📅 Без дедлайна";

        if (task.deadline) {
            const date = new Date(task.deadline);

            if (!Number.isNaN(date.getTime())) {
                deadlineText = "📅 " + date.toLocaleString(
                    "ru-RU",
                    {
                        day: "2-digit",
                        month: "2-digit",
                        year: "numeric",
                        hour: "2-digit",
                        minute: "2-digit"
                    }
                );
            }
        }

        card.appendChild(
            createElement(
                "div",
                "card-deadline",
                deadlineText
            )
        );

        card.appendChild(createAttachments(task));
        card.appendChild(createComments(task));

        initializeCard(card);

        return card;
    }

    // ==================================
    // ПЕРЕТАСКИВАНИЕ КАРТОЧЕК
    // ==================================

    function initializeCard(card) {
        card.draggable = true;

        card.addEventListener("dragstart", function (event) {
            draggedCard = card;

            originalParent = card.parentElement;
            originalNextSibling = card.nextSibling;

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
            originalParent = null;
            originalNextSibling = null;

            dropzones.forEach(zone => {
                zone.classList.remove("drag-over");
            });
        });
    }

    // ==================================
    // РАБОТА С КОЛОНКАМИ
    // ==================================

    dropzones.forEach(zone => {
        zone.addEventListener("dragover", function (event) {
            event.preventDefault();

            event.dataTransfer.dropEffect = "move";

            if (draggedCard) {
                zone.classList.add("drag-over");
            }
        });

        zone.addEventListener("dragleave", function (event) {
            if (!zone.contains(event.relatedTarget)) {
                zone.classList.remove("drag-over");
            }
        });

        zone.addEventListener("drop", async function (event) {
            event.preventDefault();

            zone.classList.remove("drag-over");

            const card = draggedCard;

            if (!card) {
                return;
            }

            const taskId = card.dataset.taskId;
            const newStatus = zone.dataset.status;
            const oldStatus = card.dataset.status;

            if (newStatus === oldStatus) {
                return;
            }

            const previousParent = originalParent;
            const previousNextSibling = originalNextSibling;

            zone.appendChild(card);
            card.dataset.status = newStatus;

            updateCounters();

            try {
                const response = await fetch(
                    getStatusUrl(taskId),
                    {
                        method: "PUT",
                        headers: getAuthHeaders({
                            "Content-Type": "application/json"
                        }),
                        credentials: "same-origin",
                        body: JSON.stringify({
                            status: newStatus
                        })
                    }
                );

                const result = await parseApiResponse(response);

                showNotification(
                    result.message || "Задача успешно перемещена!"
                );

            } catch (error) {
                console.error("Ошибка перемещения:", error);

                card.dataset.status = oldStatus;

                if (
                    previousNextSibling &&
                    previousNextSibling.parentElement === previousParent
                ) {
                    previousParent.insertBefore(
                        card,
                        previousNextSibling
                    );
                } else if (previousParent) {
                    previousParent.appendChild(card);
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
    // ЗАГРУЗКА ЗАДАЧ С СЕРВЕРА
    // ==================================

    async function loadTasks() {
        if (!window.projectTasksApiUrl) {
            console.error("Не указан URL для загрузки задач");
            showNotification("Не указан URL загрузки задач", true);
            return;
        }

        try {
            const response = await fetch(
                window.projectTasksApiUrl,
                {
                    method: "GET",
                    headers: getAuthHeaders(),
                    credentials: "same-origin"
                }
            );

            const result = await parseApiResponse(response);

            if (!Array.isArray(result.tasks)) {
                throw new Error("Сервер вернул некорректный список задач");
            }

            dropzones.forEach(zone => {
                zone.querySelectorAll(".kanban-card").forEach(card => {
                    card.remove();
                });
            });

            result.tasks.forEach(task => {
                const targetZone = document.querySelector(
                    `.kanban-dropzone[data-status="${task.status}"]`
                );

                if (!targetZone) {
                    console.warn(
                        "Неизвестный статус задачи:",
                        task.status
                    );
                    return;
                }

                const card = createTaskCard(task);

                targetZone.appendChild(card);
            });

            updateCounters();

        } catch (error) {
            console.error("Ошибка загрузки задач:", error);

            showNotification(
                error.message || "Ошибка загрузки задач",
                true
            );
        }
    }

    // ==================================
    // ПЕРВИЧНАЯ ИНИЦИАЛИЗАЦИЯ
    // ==================================

    updateCounters();

    loadTasks();
});