(function () {
  var CLAVE = "tema";
  var TEMAS = ["oscuro", "claro", "sistema"];
  var NOMBRES = { oscuro: "oscuro", claro: "claro", sistema: "el del sistema" };
  var raiz = document.documentElement;

  function guardado() {
    try {
      var valor = localStorage.getItem(CLAVE);
      return TEMAS.indexOf(valor) === -1 ? "oscuro" : valor;
    } catch (error) {
      return "oscuro";
    }
  }

  function guardar(tema) {
    try {
      localStorage.setItem(CLAVE, tema);
    } catch (error) {
      return;
    }
  }

  function siguiente(tema) {
    return TEMAS[(TEMAS.indexOf(tema) + 1) % TEMAS.length];
  }

  function rotular(boton, tema) {
    var texto = "Tema: " + NOMBRES[tema] + ". Cambiar a " + NOMBRES[siguiente(tema)];
    boton.setAttribute("aria-label", texto);
    boton.setAttribute("title", texto);
  }

  raiz.setAttribute("data-tema", guardado());
  raiz.setAttribute("data-js", "");

  function esMac() {
    var plataforma = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || "";
    return /mac|iphone|ipad/i.test(plataforma);
  }

  function enBuscar() {
    return location.pathname === "/buscar/";
  }

  function enfocarBuscador() {
    var campo = document.querySelector("pagefind-input input, .buscador input");
    if (campo) {
      campo.focus();
      return true;
    }
    return false;
  }

  document.addEventListener("DOMContentLoaded", function () {
    var boton = document.querySelector("[data-tema-boton]");
    if (boton) {
      rotular(boton, raiz.getAttribute("data-tema"));
      boton.addEventListener("click", function () {
        var tema = siguiente(raiz.getAttribute("data-tema"));
        raiz.setAttribute("data-tema", tema);
        guardar(tema);
        rotular(boton, tema);
      });
    }

    if (esMac()) {
      document.querySelectorAll("[data-atajo]").forEach(function (atajo) {
        atajo.textContent = "⌘ K";
      });
    }

    var explorar = document.querySelector("[data-explorar]");
    if (explorar) {
      document.addEventListener("click", function (evento) {
        if (explorar.open && !explorar.contains(evento.target)) {
          explorar.open = false;
        }
      });
      explorar.addEventListener("keydown", function (evento) {
        if (evento.key === "Escape" && explorar.open) {
          explorar.open = false;
          explorar.querySelector("summary").focus();
        }
      });
    }
  });

  document.addEventListener("keydown", function (evento) {
    if ((evento.key || "").toLowerCase() !== "k" || !(evento.metaKey || evento.ctrlKey) || evento.altKey) {
      return;
    }
    evento.preventDefault();
    if (!enBuscar() || !enfocarBuscador()) {
      location.href = "/buscar/";
    }
  });
})();
