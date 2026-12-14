const form = document.querySelector("#booking-form");
const submit = form.querySelector("button");
const filter = document.querySelector("#resource-filter");
const list = document.querySelector("#bookings");
const schedule = document.querySelector("#schedule-body");
const count = document.querySelector("#schedule-count");
const empty = document.querySelector("#empty");
const feedback = document.querySelector("#feedback");
const resources = new Map();

const dateFormat = new Intl.DateTimeFormat("ru-RU", {
  timeZone: "UTC", day: "numeric", month: "short", year: "numeric",
});
const timeFormat = new Intl.DateTimeFormat("ru-RU", {
  timeZone: "UTC", hour: "2-digit", minute: "2-digit",
});

let requestedList = 0;

function showFeedback(message, isError = false) {
  feedback.textContent = message;
  feedback.toggleAttribute("data-error", isError);
  feedback.hidden = !message;
}

async function request(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = body?.detail;
    throw new Error(typeof detail === "string" ? detail : "Не удалось выполнить запрос.");
  }
  if (response.status !== 204) {
    return response.json();
  }
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) {
    node.className = className;
  }
  return node;
}

async function cancelBooking(booking, button) {
  showFeedback("");
  button.disabled = true;
  try {
    await request("/bookings/" + booking.id, { method: "DELETE" });
    showFeedback("Бронь отменена. Интервал снова свободен.");
    await loadBookings();
  } catch (error) {
    showFeedback(error.message, true);
    button.disabled = false;
  }
}

function bookingRow(booking) {
  const row = element("li", "", "booking");
  const startsAt = new Date(booking.starts_at);
  const endsAt = new Date(booking.ends_at);
  const startDay = dateFormat.format(startsAt);
  const endDay = dateFormat.format(endsAt);
  const timeRange = timeFormat.format(startsAt) + "–" + timeFormat.format(endsAt) + " UTC";
  const time = element("div", "", "booking-time");
  time.append(
    element("strong", startDay === endDay ? startDay : startDay + " – " + endDay),
    element("p", timeRange)
  );

  const details = element("div", "", "booking-details");
  details.append(
    element("strong", resources.get(booking.resource_id)?.name ?? booking.resource_id),
    element("p", booking.holder)
  );

  const actions = element("div", "", "booking-actions");
  if (booking.status === "active") {
    const button = element("button", "Отменить", "secondary");
    button.type = "button";
    button.setAttribute("aria-label", "Отменить бронь №" + booking.id);
    button.addEventListener("click", () => cancelBooking(booking, button));
    actions.append(element("span", "Активна", "active"), button);
  } else {
    actions.append(element("span", "Отменена", "cancelled"));
  }

  row.append(time, details, actions);
  return row;
}

async function loadBookings() {
  const currentRequest = ++requestedList;
  schedule.setAttribute("aria-busy", "true");
  try {
    const query = filter.value ? "?" + new URLSearchParams({ resource_id: filter.value }) : "";
    const bookings = await request("/bookings" + query);
    if (currentRequest === requestedList) {
      list.replaceChildren(...bookings.map(bookingRow));
      empty.hidden = bookings.length !== 0;
      count.textContent = bookings.length ? "Записей: " + bookings.length : "";
    }
  } catch (error) {
    if (currentRequest === requestedList) {
      count.textContent = "Не удалось загрузить расписание.";
      list.replaceChildren();
      empty.hidden = true;
    }
  } finally {
    if (currentRequest === requestedList) {
      schedule.setAttribute("aria-busy", "false");
    }
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  showFeedback("");
  submit.disabled = true;

  const values = Object.fromEntries(new FormData(form));
  values.starts_at += ":00Z";
  values.ends_at += ":00Z";
  try {
    await request("/bookings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(values),
    });
    if (filter.value) {
      filter.value = values.resource_id;
    }
    showFeedback("Ресурс забронирован.");
    await loadBookings();
  } catch (error) {
    showFeedback(error.message, true);
  } finally {
    submit.disabled = false;
  }
});

filter.addEventListener("change", loadBookings);

async function initialize() {
  const hour = 3600000;
  const nextHour = Math.floor(Date.now() / hour + 1) * hour;
  form.elements.starts_at.value = new Date(nextHour).toISOString().slice(0, 16);
  form.elements.ends_at.value = new Date(nextHour + hour).toISOString().slice(0, 16);

  try {
    for (const resource of await request("/resources")) {
      resources.set(resource.id, resource);
      filter.add(new Option(resource.name, resource.id));
      form.elements.resource_id.add(new Option(resource.name, resource.id));
    }
    submit.disabled = !resources.size;
    await loadBookings();
  } catch (error) {
    showFeedback("Не удалось загрузить каталог ресурсов.", true);
    count.textContent = "Расписание недоступно.";
    schedule.setAttribute("aria-busy", "false");
  }
}

initialize();
