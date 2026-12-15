// Give Django-rendered inputs Bootstrap classes.
document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("form input:not([type=checkbox]):not([type=radio]):not([type=hidden]):not([type=file]), form textarea")
    .forEach(function (el) { el.classList.add("form-control"); });
  document.querySelectorAll("form select").forEach(function (el) { el.classList.add("form-select"); });
  document.querySelectorAll("form input[type=file]").forEach(function (el) { el.classList.add("form-control"); });
});