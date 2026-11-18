/*
 * Dashboard administrativo · Usuarios, Cuentas y Conceptos
 *
 * Usa la misma sesión y las mismas utilidades de app.js (graphql, leerSesion,
 * cerrarSesion, puede, iniciales). Cada tabla es una query; cada botón Guardar
 * es una mutation. Después de una mutación correcta la tabla se vuelve a
 * consultar: no se agregan filas "a mano". La contraseña solo viaja en el alta.
 */
"use strict";

(function () {
  const TIPOS_CUENTA = {
    CASH: "Efectivo", DEBIT: "Débito", CREDIT: "Crédito", SAVINGS: "Ahorro",
    INVESTMENT: "Inversión", WALLET: "Monedero", OTHER: "Otro",
  };
  const TIPOS_CONCEPTO = { INCOME: "Ingreso", EXPENSE: "Egreso" };

  const Q_USUARIOS = `
    query UsuariosDeLaEmpresa($companyId: ID!) {
      companyUsers(companyId: $companyId) {
        id isAdmin isActive
        role { code name }
        user { name email }
      }
    }`;
  const Q_CUENTAS = `
    query CuentasDeLaEmpresa($companyId: ID!) {
      accounts(companyId: $companyId) {
        id name accountType bankName clabe cardLastDigits isActive
      }
    }`;
  const Q_CONCEPTOS = `
    query ConceptosDeLaEmpresa($companyId: ID!) {
      concepts(companyId: $companyId) { id name conceptType isActive }
      accounts(companyId: $companyId, activeOnly: true) { id name accountType }
    }`;
  const Q_ASIGNADOS = `
    query ConceptosDeUnaCuenta($accountId: ID!) {
      accountConcepts(accountId: $accountId) {
        id isActive
        concept { id name conceptType isActive }
      }
    }`;

  const M_USUARIO = `
    mutation NuevoUsuario($input: CreateCompanyUserInput!) {
      createCompanyUser(input: $input) { id isActive user { name email } }
    }`;
  const M_DESACTIVAR = `
    mutation DesactivarUsuario($id: ID!) {
      deactivateCompanyUser(id: $id) { id isActive }
    }`;
  const M_CUENTA = `
    mutation NuevaCuenta($input: CreateAccountInput!) {
      createAccount(input: $input) { id name accountType isActive }
    }`;
  const M_CONCEPTO = `
    mutation NuevoConcepto($input: CreateConceptInput!) {
      createConcept(input: $input) { id name conceptType isActive }
    }`;
  const M_ASIGNAR = `
    mutation AsignarConcepto($input: AssignConceptToAccountInput!) {
      assignConceptToAccount(input: $input) { id isActive concept { name } }
    }`;
  const M_QUITAR = `
    mutation QuitarConcepto($accountId: ID!, $conceptId: ID!) {
      removeConceptFromAccount(accountId: $accountId, conceptId: $conceptId)
    }`;

  const estado = {
    usuarios: [], cuentas: [], conceptos: [], cuentasActivas: [], asignados: [],
    filtros: { "usuarios-estado": "todos", "cuentas-tipo": "", "conceptos-tipo": "" },
    cuentaElegida: "",
  };

  /* ---------------- utilidades ---------------- */

  function el(etiqueta, atributos = {}, ...hijos) {
    const nodo = document.createElement(etiqueta);
    for (const [k, v] of Object.entries(atributos)) {
      if (v === false || v == null) continue;
      if (k === "class") nodo.className = v;
      else if (k.startsWith("on")) nodo.addEventListener(k.slice(2), v);
      else nodo.setAttribute(k, v === true ? "" : v);
    }
    for (const h of hijos.flat()) if (h != null) nodo.append(h);
    return nodo;
  }

  function sesionVigente() {
    const sesion = leerSesion();
    if (!sesion || sesionVencida(sesion)) {
      cerrarSesion("Tu sesión expiró. Inicia sesión de nuevo.");
      return null;
    }
    return sesion;
  }

  async function pedir(query, variables) {
    const sesion = sesionVigente();
    if (!sesion) throw new ApiError("UNAUTHENTICATED", "Sin sesión");
    try {
      return await graphql(query, variables, sesion.token);
    } catch (error) {
      // Token rechazado: no se deja una tabla a medias, se vuelve al login.
      if (error.code === "UNAUTHENTICATED") {
        cerrarSesion("Tu sesión no es válida o ya venció. Inicia sesión de nuevo.");
      }
      throw error;
    }
  }

  const empresa = () => leerSesion().payload.companyId;

  function aviso(id, texto) {
    const nodo = $(id);
    nodo.textContent = texto || "";
    nodo.hidden = !texto;
  }

  let temporizador;
  function exito(id, texto) {
    aviso(id, texto);
    clearTimeout(temporizador);
    temporizador = setTimeout(() => aviso(id, ""), 5000);
  }

  function mensajeLectura(error, que) {
    if (error.code === "PERMISSION_DENIED") return `Acceso denegado: tu rol no tiene permiso para ver ${que}.`;
    return error.message;
  }

  function pastilla(texto, tipo) {
    return el("span", { class: `etiqueta etiqueta--${tipo}` }, texto);
  }

  function estadoPastilla(activo, femenino) {
    return activo
      ? pastilla(femenino ? "Activa" : "Activo", "ok")
      : pastilla(femenino ? "Inactiva" : "Inactivo", "inactiva");
  }

  function vacio(id, texto) {
    const nodo = $(id);
    nodo.textContent = texto || "";
    nodo.hidden = !texto;
  }

  /* Filtros con botones (Todos / Activos / tipo...) */
  document.querySelectorAll("[data-filtro]").forEach((grupo) => {
    grupo.addEventListener("click", (evento) => {
      const boton = evento.target.closest(".filtro");
      if (!boton) return;
      grupo.querySelectorAll(".filtro").forEach((b) => b.classList.toggle("filtro--activo", b === boton));
      estado.filtros[grupo.dataset.filtro] = boton.dataset.valor;
      pintarSegun(grupo.dataset.filtro);
    });
  });

  function pintarSegun(filtro) {
    if (filtro.startsWith("usuarios")) pintarUsuarios();
    else if (filtro.startsWith("cuentas")) pintarCuentas();
    else pintarConceptos();
  }

  /* Diálogos */
  function abrir(id) {
    const dialogo = $(id);
    const form = dialogo.querySelector("form");
    if (form && form.id) form.reset();
    const error = dialogo.querySelector("[data-error]");
    if (error) error.hidden = true;
    dialogo.showModal();
    const primero = dialogo.querySelector("input:not([type=radio]), select");
    if (primero) primero.focus();
  }
  document.querySelectorAll("dialog [data-cerrar]").forEach((b) =>
    b.addEventListener("click", () => b.closest("dialog").close()));

  function confirmar(titulo, texto, boton) {
    return new Promise((resolver) => {
      $("confirmar-titulo").textContent = titulo;
      $("confirmar-texto").textContent = texto;
      $("confirmar-boton").textContent = boton;
      const dialogo = $("dlg-confirmar");
      dialogo.returnValue = "";
      dialogo.addEventListener("close", () => resolver(dialogo.returnValue === "si"), { once: true });
      dialogo.showModal();
    });
  }

  async function guardarDesde(form, accion) {
    const error = form.querySelector("[data-error]");
    const boton = form.querySelector('button[type="submit"]');
    error.hidden = true;
    boton.disabled = true;
    try {
      await accion(new FormData(form));
      form.closest("dialog").close();
      return true;
    } catch (e) {
      // Correo duplicado, CLABE inválida, nombre repetido…: el mensaje del API, en pantalla.
      error.textContent = e.message;
      error.hidden = false;
      return false;
    } finally {
      boton.disabled = false;
    }
  }

  const texto = (fd, campo) => (fd.get(campo) || "").toString().trim() || null;

  /* ================================================================== */
  /* Usuarios                                                            */
  /* ================================================================== */

  async function cargarUsuarios() {
    $("usuarios-nuevo").hidden = !puede("company.users.write");
    aviso("usuarios-error", "");
    try {
      const datos = await pedir(Q_USUARIOS, { companyId: empresa() });
      estado.usuarios = datos.companyUsers;
    } catch (error) {
      estado.usuarios = [];
      if (error.code !== "UNAUTHENTICATED") aviso("usuarios-error", mensajeLectura(error, "los usuarios"));
    }
    pintarUsuarios();
  }

  function pintarUsuarios() {
    const lista = estado.usuarios;
    const admins = lista.filter((u) => u.isAdmin).length;
    $("usuarios-activos").textContent = lista.filter((u) => u.isActive).length;
    $("usuarios-inactivos").textContent = lista.filter((u) => !u.isActive).length;
    $("usuarios-admin").textContent = admins;
    // Debe ser 0 o 1. Más de uno es un error de datos y se muestra, no se oculta.
    $("usuarios-admin-caja").classList.toggle("conteo--alerta", admins > 1);
    $("usuarios-admin-nota").textContent = admins > 1 ? "Error de datos: debe haber 0 o 1." : "";

    const busqueda = $("usuarios-buscar").value.trim().toLowerCase();
    const filtro = estado.filtros["usuarios-estado"];
    const visibles = lista.filter((u) =>
      (filtro === "todos" || (filtro === "activos" ? u.isActive : !u.isActive)) &&
      (!busqueda || u.user.name.toLowerCase().includes(busqueda) || u.user.email.toLowerCase().includes(busqueda)));

    const escribir = puede("company.users.write");
    document.querySelector("#seccion-usuarios .acciones-col").hidden = !escribir;
    const yo = leerSesion() && leerSesion().payload.companyUserId;

    $("usuarios-filas").replaceChildren(...visibles.map((u) => {
      const fila = el("tr", { class: u.isActive ? "" : "fila-inactiva" },
        el("td", {}, el("span", { class: "cuenta" },
          el("span", { class: "avatar avatar--chico" }, iniciales(u.user.name)),
          el("span", {}, u.user.name))),
        el("td", {}, u.user.email),
        el("td", {}, u.role ? pastilla(u.role.name, "activa") : el("span", { class: "texto-suave" }, "Sin rol")),
        el("td", {}, u.isAdmin ? pastilla("Sí · principal", "principal") : el("span", { class: "texto-suave" }, "No")),
        el("td", {}, estadoPastilla(u.isActive)));
      if (escribir) {
        const puedeDesactivar = u.isActive && !u.isAdmin && u.id !== yo;
        fila.append(el("td", { class: "acciones-col" }, puedeDesactivar
          ? el("button", { class: "boton boton--suave", type: "button", onclick: () => desactivar(u) }, "Desactivar")
          : el("span", { class: "texto-suave" }, "—")));
      }
      return fila;
    }));

    vacio("usuarios-vacio", lista.length === 0
      ? (estado.usuarios.length === 0 && !$("usuarios-error").hidden ? "" : "La empresa no tiene usuarios registrados.")
      : visibles.length === 0 ? "Ningún usuario coincide con la búsqueda o el filtro." : "");
  }

  async function desactivar(usuario) {
    const si = await confirmar(
      `¿Desactivar a ${usuario.user.name}?`,
      `${usuario.user.name} dejará de operar en la empresa y ya no podrá iniciar sesión en ella. ` +
      "Es una baja lógica: la membresía queda inactiva y su historial se conserva.",
      "Desactivar");
    if (!si) return;
    let fallo = null;
    try {
      await pedir(M_DESACTIVAR, { id: usuario.id });
      exito("usuarios-exito", `${usuario.user.name} quedó inactivo. La fila se conserva.`);
    } catch (error) {
      if (error.code !== "UNAUTHENTICATED") fallo = error.message;
    }
    await cargarUsuarios();
    // El error se muestra después de recargar, para que la recarga no lo borre.
    if (fallo) aviso("usuarios-error", fallo);
  }

  $("usuarios-buscar").addEventListener("input", pintarUsuarios);
  $("usuarios-nuevo").addEventListener("click", () => abrir("dlg-usuario"));
  $("form-usuario").addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const ok = await guardarDesde(evento.target, (fd) => pedir(M_USUARIO, { input: {
      companyId: empresa(), name: texto(fd, "name"), email: texto(fd, "email"),
      password: (fd.get("password") || "").toString(),
    } }));
    if (ok) {
      exito("usuarios-exito", "Usuario creado con el rol CONSULTA.");
      cargarUsuarios();
    }
  });

  /* ================================================================== */
  /* Cuentas                                                             */
  /* ================================================================== */

  function referencia(cuenta) {
    // En la tabla no hace falta la CLABE completa: se enmascara.
    if (cuenta.cardLastDigits) return `Tarjeta •••• ${cuenta.cardLastDigits}`;
    if (cuenta.clabe) return `CLABE •••• ${cuenta.clabe.slice(-4)}`;
    return null;
  }

  async function cargarCuentas() {
    $("cuentas-nueva").hidden = !puede("accounts.write");
    aviso("cuentas-error", "");
    try {
      const datos = await pedir(Q_CUENTAS, { companyId: empresa() });
      estado.cuentas = datos.accounts;
    } catch (error) {
      estado.cuentas = [];
      if (error.code !== "UNAUTHENTICATED") aviso("cuentas-error", mensajeLectura(error, "las cuentas"));
    }
    pintarCuentas();
  }

  function pintarCuentas() {
    const lista = estado.cuentas;
    $("cuentas-total").textContent = lista.length;
    $("cuentas-activas").textContent = lista.filter((c) => c.isActive).length;
    $("cuentas-inactivas").textContent = lista.filter((c) => !c.isActive).length;

    const tipo = estado.filtros["cuentas-tipo"];
    const soloActivas = $("cuentas-solo-activas").checked;
    const busqueda = $("cuentas-buscar").value.trim().toLowerCase();
    const visibles = lista.filter((c) =>
      (!tipo || c.accountType === tipo) && (!soloActivas || c.isActive) &&
      (!busqueda || c.name.toLowerCase().includes(busqueda) || (c.bankName || "").toLowerCase().includes(busqueda)));

    $("cuentas-filas").replaceChildren(...visibles.map((c) => el("tr", { class: c.isActive ? "" : "fila-inactiva" },
      el("td", {}, el("span", { class: "cuenta" },
        el("span", { class: "cuenta__icono" }, iniciales(c.name)), el("span", {}, c.name))),
      el("td", {}, pastilla(TIPOS_CUENTA[c.accountType] || c.accountType, "tipo")),
      el("td", {}, c.bankName || el("span", { class: "texto-suave" }, "—")),
      el("td", {}, referencia(c) || el("span", { class: "texto-suave" }, "—")),
      el("td", {}, estadoPastilla(c.isActive, true)))));

    vacio("cuentas-vacio", lista.length === 0
      ? ($("cuentas-error").hidden ? "La empresa no tiene cuentas registradas." : "")
      : visibles.length === 0 ? "Ninguna cuenta coincide con el filtro." : "");
  }

  $("cuentas-buscar").addEventListener("input", pintarCuentas);
  $("cuentas-solo-activas").addEventListener("change", pintarCuentas);
  $("cuentas-nueva").addEventListener("click", () => abrir("dlg-cuenta"));
  $("form-cuenta").addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const ok = await guardarDesde(evento.target, (fd) => {
      const clabe = texto(fd, "clabe");
      if (clabe && !/^\d{18}$/.test(clabe)) throw new Error("La CLABE debe tener 18 dígitos.");
      return pedir(M_CUENTA, { input: {
        companyId: empresa(), name: texto(fd, "name"), accountType: fd.get("accountType"),
        bankName: texto(fd, "bankName"), clabe, shortDescription: texto(fd, "shortDescription"),
      } });
    });
    if (ok) {
      exito("cuentas-exito", "Cuenta creada.");
      cargarCuentas();
    }
  });

  /* ================================================================== */
  /* Conceptos                                                           */
  /* ================================================================== */

  async function cargarConceptos() {
    const escribir = puede("concepts.write");
    $("conceptos-nuevo").hidden = !escribir;
    aviso("conceptos-error", "");
    try {
      const datos = await pedir(Q_CONCEPTOS, { companyId: empresa() });
      estado.conceptos = datos.concepts;
      estado.cuentasActivas = datos.accounts;
    } catch (error) {
      estado.conceptos = [];
      estado.cuentasActivas = [];
      if (error.code !== "UNAUTHENTICATED") aviso("conceptos-error", mensajeLectura(error, "los conceptos"));
    }
    pintarConceptos();
    pintarSelectorCuentas();
    await cargarAsignados();
  }

  function pintarConceptos() {
    const lista = estado.conceptos;
    const tipo = estado.filtros["conceptos-tipo"];
    const soloActivos = $("conceptos-solo-activos").checked;
    const visibles = lista.filter((c) => (!tipo || c.conceptType === tipo) && (!soloActivos || c.isActive));

    $("conceptos-filas").replaceChildren(...visibles.map((c) => el("tr", { class: c.isActive ? "" : "fila-inactiva" },
      el("td", { class: "negrita" }, c.name),
      el("td", {}, pastilla(TIPOS_CONCEPTO[c.conceptType], c.conceptType === "INCOME" ? "ingreso" : "egreso")),
      el("td", {}, estadoPastilla(c.isActive)))));

    vacio("conceptos-vacio", lista.length === 0
      ? ($("conceptos-error").hidden ? "La empresa no tiene conceptos registrados." : "")
      : visibles.length === 0 ? "Ningún concepto coincide con el filtro." : "");
  }

  function pintarSelectorCuentas() {
    const selector = $("asignar-cuenta");
    const cuentas = estado.cuentasActivas;
    if (!cuentas.some((c) => c.id === estado.cuentaElegida)) {
      estado.cuentaElegida = cuentas.length ? cuentas[0].id : "";
    }
    selector.replaceChildren(...cuentas.map((c) =>
      el("option", { value: c.id, selected: c.id === estado.cuentaElegida },
        `${c.name} · ${TIPOS_CUENTA[c.accountType] || c.accountType}`)));
    selector.disabled = cuentas.length === 0;
  }

  async function cargarAsignados() {
    aviso("asignados-error", "");
    const cuenta = estado.cuentaElegida;
    if (!cuenta) {
      estado.asignados = [];
      pintarAsignados();
      return;
    }
    try {
      const datos = await pedir(Q_ASIGNADOS, { accountId: cuenta });
      estado.asignados = datos.accountConcepts.filter((r) => r.isActive);
    } catch (error) {
      estado.asignados = [];
      if (error.code !== "UNAUTHENTICATED") aviso("asignados-error", mensajeLectura(error, "los conceptos de la cuenta"));
    }
    pintarAsignados();
  }

  function pintarAsignados() {
    const escribir = puede("concepts.write");
    const cuenta = estado.cuentaElegida;
    $("asignados-lista").replaceChildren(...estado.asignados.map((r) => el("li", { class: "asignado" },
      el("span", { class: "asignado__nombre" }, r.concept.name),
      pastilla(TIPOS_CONCEPTO[r.concept.conceptType], r.concept.conceptType === "INCOME" ? "ingreso" : "egreso"),
      escribir ? el("button", { class: "boton boton--suave", type: "button", onclick: () => quitar(r.concept) }, "Quitar") : null)));

    vacio("asignados-vacio", !cuenta
      ? "La empresa no tiene cuentas activas. Crea una en la sección Cuentas."
      : estado.asignados.length === 0 && $("asignados-error").hidden ? "Esta cuenta todavía no acepta ningún concepto." : "");

    // El selector incluye los ya asignados: si se vuelve a elegir uno, el API rechaza el duplicado.
    const asignados = new Set(estado.asignados.map((r) => r.concept.id));
    const opciones = estado.conceptos.filter((c) => c.isActive);
    $("asignar-concepto").replaceChildren(...opciones.map((c) => el("option", { value: c.id },
      `${c.name} · ${TIPOS_CONCEPTO[c.conceptType]}${asignados.has(c.id) ? " (ya asignado)" : ""}`)));
    $("form-asignar").hidden = !escribir || !cuenta || opciones.length === 0;
  }

  async function quitar(concepto) {
    const cuenta = estado.cuentasActivas.find((c) => c.id === estado.cuentaElegida);
    const si = await confirmar(
      `¿Quitar ${concepto.name} de ${cuenta ? cuenta.name : "la cuenta"}?`,
      "La cuenta dejará de aceptar este concepto en movimientos nuevos. El concepto sigue en el " +
      "catálogo y los movimientos anteriores no cambian.",
      "Quitar");
    if (!si) return;
    let fallo = null;
    try {
      await pedir(M_QUITAR, { accountId: estado.cuentaElegida, conceptId: concepto.id });
      exito("asignados-exito", `${concepto.name} se quitó de la cuenta.`);
    } catch (error) {
      if (error.code !== "UNAUTHENTICATED") fallo = error.message;
    }
    await cargarAsignados();
    if (fallo) aviso("asignados-error", fallo);
  }

  $("asignar-cuenta").addEventListener("change", (evento) => {
    estado.cuentaElegida = evento.target.value;
    aviso("asignados-exito", "");
    cargarAsignados();
  });
  $("conceptos-solo-activos").addEventListener("change", pintarConceptos);
  $("conceptos-nuevo").addEventListener("click", () => abrir("dlg-concepto"));
  $("form-concepto").addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const ok = await guardarDesde(evento.target, (fd) => pedir(M_CONCEPTO, { input: {
      companyId: empresa(), name: texto(fd, "name"), conceptType: fd.get("conceptType"),
      shortDescription: texto(fd, "shortDescription"),
    } }));
    if (ok) {
      exito("conceptos-exito", "Concepto creado.");
      cargarConceptos();
    }
  });
  $("form-asignar").addEventListener("submit", async (evento) => {
    evento.preventDefault();
    aviso("asignados-exito", "");
    const conceptId = $("asignar-concepto").value;
    let fallo = null;
    try {
      const datos = await pedir(M_ASIGNAR, { input: { accountId: estado.cuentaElegida, conceptId } });
      exito("asignados-exito", `${datos.assignConceptToAccount.concept.name} quedó asignado a la cuenta.`);
    } catch (error) {
      // Ej. "El concepto ya está asignado a esta cuenta."
      if (error.code !== "UNAUTHENTICATED") fallo = error.message;
    }
    await cargarAsignados();
    if (fallo) {
      aviso("asignados-exito", "");
      aviso("asignados-error", fallo);
      // Se conserva la elección para que se vea qué concepto se intentó asignar.
      $("asignar-concepto").value = conceptId;
    }
  });

  /* ---------------- punto de entrada desde app.js ---------------- */

  window.Admin = {
    // Al cerrar sesión no queda nada de la sesión anterior en las tablas.
    limpiar() {
      Object.assign(estado, { usuarios: [], cuentas: [], conceptos: [], cuentasActivas: [], asignados: [], cuentaElegida: "" });
      ["usuarios-filas", "cuentas-filas", "conceptos-filas", "asignados-lista", "asignar-cuenta", "asignar-concepto"]
        .forEach((id) => $(id).replaceChildren());
      ["usuarios-error", "usuarios-exito", "cuentas-error", "cuentas-exito", "conceptos-error",
        "conceptos-exito", "asignados-error", "asignados-exito"].forEach((id) => aviso(id, ""));
      ["usuarios-nuevo", "cuentas-nueva", "conceptos-nuevo", "form-asignar"].forEach((id) => { $(id).hidden = true; });
      document.querySelectorAll("dialog[open]").forEach((d) => d.close());
    },
    cargar(ruta) {
      if (ruta === "usuarios") cargarUsuarios();
      else if (ruta === "cuentas") cargarCuentas();
      else if (ruta === "conceptos") cargarConceptos();
    },
  };
})();
