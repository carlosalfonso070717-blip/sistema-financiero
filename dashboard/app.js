/*
 * Dashboard financiero · Sistema General de Ingresos
 *
 * Cliente sin dependencias: hace fetch a GraphQL. Todos los números salen de
 * generalBalance; aquí no se recalcula nada, solo se da formato al texto que
 * envía el servidor. El token se guarda en sessionStorage y nunca en el código.
 */
"use strict";

// El dashboard se sirve desde el mismo origen que el API (/dashboard/).
// Si se sirve desde otro origen, cambia esta URL y configura CORS_ORIGINS en el backend.
const API_URL = "/graphql";

// Período de demostración (datos de la actividad 7 del Parcial II).
const PERIODO_INICIAL = { from: "2026-10-26", to: "2026-10-30" };

const CLAVE_SESION = "dashboard.sesion";
const CLAVE_PERIODO = "dashboard.periodo";

const MUTATION_LOGIN = `
  mutation IniciarSesion($email: String!, $password: String!, $companyId: ID) {
    login(input: { email: $email, password: $password, companyId: $companyId }) {
      token
      tokenType
      user { name email }
    }
  }`;

const QUERY_PERMISOS = `query PermisosDeLaSesion { myPermissions }`;

const QUERY_EMPRESA = `
  query NombreEmpresa($companyId: ID!) {
    company(id: $companyId) { name }
  }`;

const QUERY_INDICADORES = `
  query IndicadoresEmpresa($from: Date!, $to: Date!) {
    generalBalance(fromDate: $from, toDate: $to) {
      companyId
      currency
      fromDate
      toDate
      openingBalance
      totalIncome
      totalExpense
      profit
      closingBalance
      isInRed
      accountsInRed
      accounts {
        accountId
        accountName
        isActive
        openingBalance
        totalIncome
        totalExpense
        profit
        closingBalance
        isInRed
      }
    }
  }`;

const $ = (id) => document.getElementById(id);

/* ------------------------------------------------------------------ */
/* Comunicación con GraphQL                                            */
/* ------------------------------------------------------------------ */

class ApiError extends Error {
  constructor(code, message) {
    super(message);
    this.code = code;
  }
}

async function graphql(query, variables, token) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;

  let respuesta;
  try {
    respuesta = await fetch(API_URL, {
      method: "POST",
      headers,
      body: JSON.stringify({ query, variables }),
    });
  } catch {
    throw new ApiError("NETWORK", "No se pudo conectar con el servidor. Revisa que el API esté encendido.");
  }

  let cuerpo;
  try {
    cuerpo = await respuesta.json();
  } catch {
    throw new ApiError("NETWORK", `El servidor respondió con un error (${respuesta.status}).`);
  }

  if (cuerpo.errors && cuerpo.errors.length) {
    const error = cuerpo.errors[0];
    const code = (error.extensions && error.extensions.code) || "GRAPHQL_ERROR";
    throw new ApiError(code, error.message);
  }
  return cuerpo.data;
}

/* ------------------------------------------------------------------ */
/* Sesión                                                              */
/* ------------------------------------------------------------------ */

function leerPayload(token) {
  // Solo lee los datos visibles del JWT (companyId, exp). La firma la valida el servidor.
  try {
    const base64 = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return JSON.parse(atob(base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), "=")));
  } catch {
    return null;
  }
}

function leerSesion() {
  try {
    const sesion = JSON.parse(sessionStorage.getItem(CLAVE_SESION));
    if (!sesion || !sesion.token) return null;
    const payload = leerPayload(sesion.token);
    if (!payload || !payload.companyId) return null;
    return { ...sesion, payload };
  } catch {
    return null;
  }
}

function sesionVencida(sesion) {
  return !sesion.payload.exp || sesion.payload.exp * 1000 <= Date.now();
}

function guardarSesion(token, usuario) {
  sessionStorage.setItem(CLAVE_SESION, JSON.stringify({ token, usuario }));
}

function cerrarSesion(mensaje) {
  sessionStorage.removeItem(CLAVE_SESION);
  limpiarResultado();
  $("estado").hidden = true;
  $("empresa-nombre").textContent = "—";
  $("usuario-nombre").textContent = "";
  $("usuario-correo").textContent = "";
  $("usuario-iniciales").textContent = "·";
  permisosSesion = new Set();
  if (window.Admin) window.Admin.limpiar();
  if (window.Graficas) window.Graficas.limpiar();
  document.querySelectorAll("[data-empresa]").forEach((el) => { el.textContent = "—"; });
  mostrarLogin(mensaje);
}

/* ------------------------------------------------------------------ */
/* Formato (sin aritmética de punto flotante)                          */
/* ------------------------------------------------------------------ */

function formatoDinero(texto) {
  // "1800.00" -> "$1,800.00"; "-200.00" -> "-$200.00". Se respeta el texto del servidor.
  const m = /^(-)?(\d+)(?:\.(\d+))?$/.exec(String(texto).trim());
  if (!m) return String(texto);
  const [, signo, enteros, decimales = ""] = m;
  const miles = enteros.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const centavos = (decimales + "00").slice(0, 2);
  return `${signo ? "-" : ""}$${miles}.${centavos}`;
}

function esNegativo(texto) {
  return String(texto).trim().startsWith("-") && !/^-0+(\.0+)?$/.test(String(texto).trim());
}

const MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

function formatoPeriodo(desde, hasta) {
  // "2026-10-26", "2026-10-30" -> "26 oct – 30 oct 2026" (sin Date: evita corrimientos de zona horaria).
  const parte = (iso) => {
    const [a, m, d] = String(iso).split("-");
    return { a, texto: `${Number(d)} ${MESES_CORTOS[Number(m) - 1]}` };
  };
  const i = parte(desde), f = parte(hasta);
  return i.a === f.a ? `${i.texto} – ${f.texto} ${f.a}` : `${i.texto} ${i.a} – ${f.texto} ${f.a}`;
}

function formatoFecha(iso) {
  // "2026-10-26" -> "26/10/2026" sin pasar por Date (evita corrimientos de zona horaria).
  const [a, m, d] = String(iso).split("-");
  return `${d}/${m}/${a}`;
}

/* ------------------------------------------------------------------ */
/* Vistas                                                              */
/* ------------------------------------------------------------------ */

function mostrarLogin(mensaje) {
  $("vista-dashboard").hidden = true;
  $("vista-login").hidden = false;
  const aviso = $("login-error");
  aviso.textContent = mensaje || "";
  aviso.hidden = !mensaje;
  $("login-password").value = "";
  mostrarContrasena(false);
  $("login-email").focus();
}

function mostrarContrasena(visible) {
  // Botón "Mostrar / Ocultar" del campo de contraseña.
  $("login-password").type = visible ? "text" : "password";
  const boton = $("login-ver");
  boton.textContent = visible ? "Ocultar" : "Mostrar";
  boton.setAttribute("aria-pressed", String(visible));
  boton.setAttribute("aria-label", visible ? "Ocultar contraseña" : "Mostrar contraseña");
}

function mostrarDashboard(sesion) {
  $("vista-login").hidden = true;
  $("vista-dashboard").hidden = false;
  const usuario = sesion.usuario || {};
  $("usuario-nombre").textContent = usuario.name || "";
  $("usuario-correo").textContent = usuario.email || "";
  $("usuario-iniciales").textContent = iniciales(usuario.name || usuario.email || "");
  const hora = new Date().getHours();
  const saludo = hora < 12 ? "Buenos días" : hora < 19 ? "Buenas tardes" : "Buenas noches";
  const nombre = String(usuario.name || "").trim().split(/\s+/)[0];
  document.querySelectorAll("[data-saludo]").forEach((el) => {
    el.textContent = nombre ? `${saludo}, ${nombre}` : saludo;
  });
  const periodo = leerPeriodoGuardado();
  $("fecha-desde").value = periodo.from;
  $("fecha-hasta").value = periodo.to;
  cargarEmpresa(sesion);
  cargarPermisos(sesion).then(mostrarRuta);
}

/* ------------------------------------------------------------------ */
/* Navegación: dashboard financiero y administrativo                   */
/* ------------------------------------------------------------------ */

const RUTAS = ["financiero", "graficas-cuenta", "graficas-empresa", "usuarios", "cuentas", "conceptos", "roles"];

// Secciones que usan el período del encabezado (un solo formulario para todas).
const RUTAS_CON_PERIODO = ["financiero", "graficas-cuenta", "graficas-empresa"];

// Cada sección del menú se dibuja solo si el rol de la sesión puede leerla.
const PERMISOS_RUTA = {
  financiero: ["accounts.read", "transactions.read"],
  "graficas-cuenta": ["accounts.read", "transactions.read"],
  "graficas-empresa": ["accounts.read", "transactions.read"],
  usuarios: ["company.users.read"],
  cuentas: ["accounts.read"],
  conceptos: ["concepts.read"],
  roles: ["roles.read"],
};

function rutaPermitida(ruta) {
  return PERMISOS_RUTA[ruta].every((p) => permisosSesion.has(p));
}

function aplicarMenu() {
  document.querySelectorAll(".menu__item[data-ruta]").forEach((enlace) => {
    enlace.hidden = !rutaPermitida(enlace.dataset.ruta);
  });
  const grupos = {
    finanzas: ["financiero"],
    graficas: ["graficas-cuenta", "graficas-empresa"],
    administracion: ["usuarios", "cuentas", "conceptos", "roles"] };
  for (const [grupo, rutas] of Object.entries(grupos)) {
    const titulo = document.querySelector(`.menu__grupo[data-grupo="${grupo}"]`);
    if (titulo) titulo.hidden = !rutas.some(rutaPermitida);
  }
}
let permisosSesion = new Set();

function puede(permiso) {
  // Solo decide qué botones se dibujan; el servidor vuelve a exigir el permiso.
  return permisosSesion.has(permiso);
}

async function cargarPermisos(sesion) {
  try {
    const datos = await graphql(QUERY_PERMISOS, {}, sesion.token);
    permisosSesion = new Set(datos.myPermissions);
  } catch (error) {
    permisosSesion = new Set();
    if (error.code === "UNAUTHENTICATED") cerrarSesion("Tu sesión no es válida o ya venció. Inicia sesión de nuevo.");
  }
}

function rutaActual() {
  const ruta = location.hash.replace(/^#\/?/, "");
  if (RUTAS.includes(ruta) && rutaPermitida(ruta)) return ruta;
  // Sin permiso para la sección pedida: la primera que sí pueda ver.
  return RUTAS.find(rutaPermitida) || null;
}

function mostrarRuta() {
  if ($("vista-dashboard").hidden) return;
  aplicarMenu();
  const ruta = rutaActual();
  if (!ruta) {
    // El aviso vive en la sección financiera: se muestra sin indicadores.
    document.querySelectorAll("[data-seccion]").forEach((seccion) => {
      seccion.hidden = seccion.dataset.seccion !== "financiero";
    });
    $("barra-periodo").hidden = true;
    limpiarResultado();
    mostrarEstado("denegado", "Sin secciones disponibles", "Tu rol no tiene permisos de lectura en este sistema.");
    return;
  }
  document.querySelectorAll("[data-seccion]").forEach((seccion) => {
    seccion.hidden = seccion.dataset.seccion !== ruta;
  });
  $("barra-periodo").hidden = !RUTAS_CON_PERIODO.includes(ruta);
  document.querySelectorAll(".menu__item[data-ruta]").forEach((enlace) => {
    const activo = enlace.dataset.ruta === ruta;
    enlace.classList.toggle("menu__item--activo", activo);
    if (activo) enlace.setAttribute("aria-current", "page");
    else enlace.removeAttribute("aria-current");
  });
  window.scrollTo(0, 0);
  cargarRuta(ruta);
}

function cargarRuta(ruta) {
  if (ruta === "financiero") consultarIndicadores();
  else if (ruta.startsWith("graficas")) { if (window.Graficas) window.Graficas.cargar(ruta); }
  else if (window.Admin) window.Admin.cargar(ruta);
}

window.addEventListener("hashchange", mostrarRuta);

async function cargarEmpresa(sesion) {
  // El nombre sale de la empresa del token; si no se puede leer, se muestra su id.
  const id = sesion.payload.companyId;
  $("empresa-nombre").textContent = `Empresa ${id}`;
  document.querySelectorAll("[data-empresa]").forEach((el) => { el.textContent = `Empresa ${id}`; });
  try {
    const datos = await graphql(QUERY_EMPRESA, { companyId: id }, sesion.token);
    if (datos.company) {
      $("empresa-nombre").textContent = datos.company.name;
      $("empresa-nombre").title = datos.company.name;
      document.querySelectorAll("[data-empresa]").forEach((el) => { el.textContent = datos.company.name; });
    }
  } catch { /* se conserva el identificador visible */ }
}

function mostrarEstado(tipo, titulo, texto) {
  const estado = $("estado");
  estado.className = `estado${tipo ? ` estado--${tipo}` : ""}`;
  estado.replaceChildren();
  if (titulo) {
    const h = document.createElement("h2");
    h.textContent = titulo;
    estado.append(h);
  }
  const p = document.createElement("p");
  p.textContent = texto;
  estado.append(p);
  estado.hidden = false;
}

function iniciales(texto) {
  const partes = String(texto).trim().split(/\s+/).filter(Boolean);
  if (!partes.length) return "·";
  return (partes[0][0] + (partes.length > 1 ? partes[partes.length - 1][0] : "")).toUpperCase();
}

function limpiarResultado() {
  // Nunca se deja un período viejo con etiquetas nuevas.
  $("resultado").hidden = true;
  $("detalle-filas").replaceChildren();
  $("grafica-flujo").replaceChildren();
  $("grafica-saldos").replaceChildren();
  $("riesgo-cuentas-nombres").replaceChildren();
  $("periodo-etiqueta").textContent = "Sin período consultado";
}

/* ------------------------------------------------------------------ */
/* Período                                                             */
/* ------------------------------------------------------------------ */

function leerPeriodoGuardado() {
  try {
    const p = JSON.parse(sessionStorage.getItem(CLAVE_PERIODO));
    if (p && p.from && p.to) return p;
  } catch { /* se usa el período inicial */ }
  return { ...PERIODO_INICIAL };
}

function validarPeriodo(desde, hasta) {
  if (!desde || !hasta) return "Elige la fecha inicial y la fecha final.";
  if (desde > hasta) return "La fecha inicial (fromDate) no puede ser posterior a la fecha final (toDate).";
  return null;
}

function periodoElegido() {
  // Única lectura del período: la usan los indicadores y las gráficas.
  // Devuelve null (y muestra el aviso) si el período no es válido; así no se llama al API.
  const desde = $("fecha-desde").value;
  const hasta = $("fecha-hasta").value;
  const aviso = $("periodo-error");
  const problema = validarPeriodo(desde, hasta);
  if (problema) {
    aviso.textContent = problema;
    aviso.hidden = false;
    return null;
  }
  aviso.hidden = true;
  sessionStorage.setItem(CLAVE_PERIODO, JSON.stringify({ from: desde, to: hasta }));
  return { from: desde, to: hasta };
}

/* ------------------------------------------------------------------ */
/* Consulta y pintado                                                  */
/* ------------------------------------------------------------------ */

let consultaActual = 0;

async function consultarIndicadores() {
  const sesion = leerSesion();
  if (!sesion || sesionVencida(sesion)) {
    cerrarSesion("Tu sesión expiró. Inicia sesión de nuevo.");
    return;
  }

  const periodo = periodoElegido();
  if (!periodo) {
    // No se llama al API con un período inválido.
    limpiarResultado();
    $("estado").hidden = true;
    return;
  }
  const { from: desde, to: hasta } = periodo;

  const id = ++consultaActual;
  limpiarResultado();
  mostrarEstado(null, null, "Consultando indicadores…");
  $("boton-actualizar").disabled = true;

  try {
    const datos = await graphql(QUERY_INDICADORES, { from: desde, to: hasta }, sesion.token);
    if (id !== consultaActual) return; // llegó una respuesta de una consulta anterior
    pintar(datos.generalBalance);
    $("estado").hidden = true;
  } catch (error) {
    if (id !== consultaActual) return;
    manejarError(error);
  } finally {
    if (id === consultaActual) $("boton-actualizar").disabled = false;
  }
}

function manejarError(error) {
  limpiarResultado();
  switch (error.code) {
    case "UNAUTHENTICATED":
      cerrarSesion("Tu sesión no es válida o ya venció. Inicia sesión de nuevo.");
      break;
    case "PERMISSION_DENIED":
      mostrarEstado(
        "denegado",
        "Acceso denegado",
        "Tu rol no tiene permiso para ver los balances de la empresa (se requiere leer cuentas y movimientos). Pide a un administrador que te lo asigne.",
      );
      break;
    case "MEMBERSHIP_NOT_FOUND":
      cerrarSesion("Tu acceso a esta empresa ya no está activo.");
      break;
    case "VALIDATION_ERROR":
      mostrarEstado("error", "Período no válido", error.message);
      break;
    default:
      mostrarEstado("error", "No se pudieron cargar los indicadores", error.message);
  }
}

function ponerDinero(id, texto) {
  const el = $(id);
  el.textContent = formatoDinero(texto);
  el.classList.toggle("valor-negativo", esNegativo(texto));
}

function pintar(balance) {
  // El período y la moneda mostrados salen de la respuesta, no de los campos del formulario.
  $("moneda").textContent = balance.currency;
  $("periodo-etiqueta").textContent = formatoPeriodo(balance.fromDate, balance.toDate);

  // Indicadores generales
  ponerDinero("ind-inicial", balance.openingBalance);
  ponerDinero("ind-ingresos", balance.totalIncome);
  ponerDinero("ind-egresos", balance.totalExpense);
  ponerDinero("ind-profit", balance.profit);
  ponerDinero("ind-final", balance.closingBalance);
  $("ind-ingresos").classList.remove("valor-negativo");
  $("ind-egresos").classList.remove("valor-negativo");
  $("tarjeta-final").classList.toggle("es-rojo", balance.isInRed);
  $("final-estado").textContent = balance.isInRed ? "En números rojos" : "Al corriente";
  $("final-estado").className = `etiqueta etiqueta--${balance.isInRed ? "negativo" : "positivo"}`;

  // Estado de riesgo: general en rojo y cuentas en rojo son dos preguntas distintas.
  const general = $("riesgo-general");
  general.classList.toggle("es-rojo", balance.isInRed);
  $("riesgo-general-valor").textContent = balance.isInRed
    ? "En números rojos"
    : "Sin números rojos";

  const cuentasRojas = balance.accounts.filter((a) => a.isInRed);
  $("riesgo-cuentas").classList.toggle("es-rojo", balance.accountsInRed > 0);
  $("riesgo-cuentas-valor").textContent =
    `${balance.accountsInRed} de ${balance.accounts.length} ${balance.accounts.length === 1 ? "cuenta" : "cuentas"}`;
  // Lista de las cuentas en rojo con su saldo final (sustituye al anillo).
  const lista = $("riesgo-cuentas-nombres");
  if (cuentasRojas.length) {
    lista.replaceChildren(...cuentasRojas.map((a) => {
      const li = document.createElement("li");
      const nombre = document.createElement("span");
      nombre.textContent = a.accountName;
      const monto = document.createElement("span");
      monto.className = "riesgo__monto";
      monto.textContent = formatoDinero(a.closingBalance);
      li.append(nombre, monto);
      return li;
    }));
  } else {
    const li = document.createElement("li");
    li.className = "riesgo__vacio";
    li.textContent = "Ninguna cuenta tiene saldo final negativo.";
    lista.replaceChildren(li);
  }
  dibujarFlujo(balance.accounts);
  dibujarSaldos(balance.accounts);

  // Detalle por cuenta
  $("detalle-resumen").textContent =
    `${balance.accounts.length} ${balance.accounts.length === 1 ? "cuenta" : "cuentas"} · ordenadas por id`;
  const filas = $("detalle-filas");
  filas.replaceChildren(...balance.accounts.map(filaCuenta));
  const sinCuentas = balance.accounts.length === 0;
  $("detalle-vacio").hidden = !sinCuentas;
  $("detalle-tabla-contenedor").hidden = sinCuentas;

  $("resultado").hidden = false;
}

function celda(texto, clase) {
  const td = document.createElement("td");
  if (clase) td.className = clase;
  td.textContent = texto;
  return td;
}

function etiqueta(texto, tipo) {
  const span = document.createElement("span");
  span.className = `etiqueta etiqueta--${tipo}`;
  span.textContent = texto;
  return span;
}

function filaCuenta(cuenta) {
  const tr = document.createElement("tr");
  if (cuenta.isInRed) tr.className = "es-rojo";

  const nombre = document.createElement("td");
  const caja = document.createElement("span");
  caja.className = "cuenta";
  const icono = document.createElement("span");
  icono.className = "cuenta__icono";
  icono.textContent = iniciales(cuenta.accountName);
  const texto = document.createElement("span");
  texto.textContent = cuenta.accountName;
  caja.append(icono, texto);
  nombre.append(caja);
  const estado = document.createElement("td");
  estado.append(cuenta.isActive ? etiqueta("Activa", "positivo") : etiqueta("Inactiva", "neutro"));

  const dinero = (valor, rojoSiNegativo) => {
    const td = celda(formatoDinero(valor), "num");
    if (esNegativo(valor)) td.classList.add(rojoSiNegativo ? "valor-rojo" : "valor-negativo");
    return td;
  };

  const riesgo = document.createElement("td");
  riesgo.append(cuenta.isInRed ? etiqueta("En números rojos", "negativo") : etiqueta("Al corriente", "positivo"));

  tr.append(
    nombre,
    estado,
    dinero(cuenta.openingBalance, true),
    celda(formatoDinero(cuenta.totalIncome), "num"),
    celda(formatoDinero(cuenta.totalExpense), "num"),
    dinero(cuenta.profit, false),
    dinero(cuenta.closingBalance, true),
    riesgo,
  );
  return tr;
}

/* ------------------------------------------------------------------ */
/* Gráficas (opcionales)                                               */
/* Solo dibujan generalBalance.accounts. Los números se convierten a   */
/* Number únicamente para el tamaño de las barras; las etiquetas usan  */
/* el texto del servidor. No se recalcula ningún total.                */
/* ------------------------------------------------------------------ */

const SVG_NS = "http://www.w3.org/2000/svg";

function paletaSvg() {
  // Colores de las gráficas SVG según el tema activo.
  return document.documentElement.dataset.tema === "claro"
    ? { ingreso: "#4d7c0f", egreso: "#d97706", rejilla: "#e2e6ea", suave: "#5f6b76", medio: "#4a5560" }
    : { ingreso: "#c6f432", egreso: "#f59e0b", rejilla: "#262b31", suave: "#8a929b", medio: "#a9b0b8" };
}

function svg(nombre, atributos = {}, hijos = []) {
  const el = document.createElementNS(SVG_NS, nombre);
  for (const [k, v] of Object.entries(atributos)) el.setAttribute(k, v);
  el.append(...hijos);
  return el;
}

function texto(contenido, atributos) {
  const t = svg("text", atributos);
  t.textContent = contenido;
  return t;
}

function sinDatos(contenedor, mensaje) {
  const p = document.createElement("p");
  p.className = "sin-datos";
  p.textContent = mensaje;
  contenedor.replaceChildren(p);
}

function escalaBonita(maximo) {
  if (maximo <= 0) return 1;
  const potencia = 10 ** Math.floor(Math.log10(maximo));
  for (const m of [1, 2, 2.5, 5, 10]) if (m * potencia >= maximo) return m * potencia;
  return 10 * potencia;
}

function etiquetaEje(valor) {
  return "$" + Math.round(valor).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

function dibujarFlujo(cuentas) {
  const contenedor = $("grafica-flujo");
  if (!cuentas.length) return sinDatos(contenedor, "Sin cuentas para graficar.");

  const ancho = 640, alto = 260, izq = 64, abajo = 34, arriba = 14;
  const valores = cuentas.flatMap((c) => [Number(c.totalIncome), Number(c.totalExpense)]);
  const tope = escalaBonita(Math.max(...valores, 0));
  const y = (v) => arriba + (alto - arriba - abajo) * (1 - v / tope);
  const grupo = (ancho - izq - 10) / cuentas.length;
  const barra = Math.min(34, grupo / 3.2);

  const elementos = [];
  for (let i = 0; i <= 4; i++) {
    const v = (tope / 4) * i;
    elementos.push(
      svg("line", { x1: izq, x2: ancho - 6, y1: y(v), y2: y(v), stroke: paletaSvg().rejilla, "stroke-dasharray": i ? "4 6" : "0" }),
      texto(etiquetaEje(v), { x: izq - 10, y: y(v) + 4, "text-anchor": "end", "font-size": 11, fill: paletaSvg().suave, "font-weight": 500 }),
    );
  }
  cuentas.forEach((c, i) => {
    const centro = izq + grupo * i + grupo / 2;
    const pares = [
      [Number(c.totalIncome), paletaSvg().ingreso, c.totalIncome, "Ingresos"],
      [Number(c.totalExpense), paletaSvg().egreso, c.totalExpense, "Egresos"],
    ];
    pares.forEach(([v, color, original, tipo], j) => {
      const x = centro + (j === 0 ? -barra - 3 : 3);
      const alto_barra = Math.max(v > 0 ? 4 : 0, y(0) - y(v));
      const rect = svg("rect", { x, y: y(0) - alto_barra, width: barra, height: alto_barra, rx: 8, fill: color });
      const titulo = svg("title");
      titulo.textContent = `${c.accountName} · ${tipo}: ${formatoDinero(original)}`;
      rect.append(titulo);
      elementos.push(rect);
    });
    elementos.push(texto(c.accountName, {
      x: centro, y: alto - 12, "text-anchor": "middle", "font-size": 12, fill: paletaSvg().medio, "font-weight": 600,
    }));
  });
  contenedor.replaceChildren(svg("svg", {
    viewBox: `0 0 ${ancho} ${alto}`, role: "img",
    "aria-label": "Ingresos y egresos del período por cuenta",
  }, elementos));
}

function dibujarSaldos(cuentas) {
  const contenedor = $("grafica-saldos");
  if (!cuentas.length) return sinDatos(contenedor, "Sin cuentas para graficar.");

  const valores = cuentas.map((c) => Number(c.closingBalance));
  const maxPos = Math.max(0, ...valores), maxNeg = Math.max(0, ...valores.map((v) => -v));
  const rango = maxPos + maxNeg || 1;
  const cero = (maxNeg / rango) * 100; // posición de la línea del cero, en %

  contenedor.replaceChildren(...cuentas.map((c) => {
    const v = Number(c.closingBalance);
    const fila = document.createElement("div");
    fila.className = "saldo-fila";
    const nombre = document.createElement("span");
    nombre.className = "saldo-fila__nombre";
    nombre.textContent = c.accountName;

    const pista = document.createElement("div");
    pista.className = "saldo-fila__pista";
    const lineaCero = document.createElement("span");
    lineaCero.className = "saldo-fila__cero";
    lineaCero.style.left = `${cero}%`;
    const barra = document.createElement("span");
    barra.className = `saldo-fila__barra${c.isInRed ? " saldo-fila__barra--rojo" : ""}`;
    const largo = (Math.abs(v) / rango) * 100;
    barra.style.left = `${v < 0 ? cero - largo : cero}%`;
    barra.style.width = `${largo}%`;
    const monto = document.createElement("span");
    monto.className = "saldo-fila__monto";
    monto.textContent = formatoDinero(c.closingBalance);
    // El monto va junto a la barra; si no cabe afuera, se escribe dentro en blanco.
    if (v < 0) {
      monto.style.color = "var(--rojo)";
      if (cero - largo < 30) monto.style.left = `${cero}%`; // sin espacio a la izquierda: va junto al cero
      else monto.style.right = `${100 - (cero - largo)}%`;
    } else if (cero + largo > 70) {
      monto.style.right = `${100 - (cero + largo)}%`;
      monto.style.color = "#fff";
    } else {
      monto.style.left = `${cero + largo}%`;
    }
    pista.append(barra, lineaCero, monto);
    fila.append(nombre, pista);
    fila.title = `${c.accountName}: ${formatoDinero(c.closingBalance)}`;
    return fila;
  }));
}

/* ------------------------------------------------------------------ */
/* Eventos                                                             */
/* ------------------------------------------------------------------ */

$("login-ver").addEventListener("click", (evento) => {
  evento.preventDefault(); // no enfoca ni envía el formulario
  mostrarContrasena($("login-password").type === "password");
  $("login-password").focus();
});

$("form-login").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const email = $("login-email").value.trim();
  const password = $("login-password").value;
  const companyId = $("login-company").value.trim() || null;
  const aviso = $("login-error");

  if (!email || !password) {
    aviso.textContent = "Escribe tu correo y tu contraseña.";
    aviso.hidden = false;
    return;
  }

  const boton = $("login-boton");
  boton.disabled = true;
  boton.textContent = "Entrando…";
  aviso.hidden = true;
  try {
    const datos = await graphql(MUTATION_LOGIN, { email, password, companyId });
    guardarSesion(datos.login.token, datos.login.user);
    mostrarDashboard(leerSesion());
  } catch (error) {
    const mensajes = {
      INVALID_CREDENTIALS: "Correo o contraseña incorrectos.",
      ACCOUNT_DISABLED: "Tu cuenta está deshabilitada.",
      VALIDATION_ERROR: error.message,
    };
    aviso.textContent = mensajes[error.code] || error.message;
    aviso.hidden = false;
  } finally {
    boton.disabled = false;
    boton.textContent = "Iniciar sesión";
  }
});

$("form-periodo").addEventListener("submit", (evento) => {
  evento.preventDefault();
  // Actualizar recarga la sección visible con el período del formulario.
  const ruta = rutaActual();
  if (ruta && RUTAS_CON_PERIODO.includes(ruta)) cargarRuta(ruta);
});

document.querySelectorAll(".atajos [data-desde]").forEach((boton) => {
  boton.addEventListener("click", () => {
    const menu = boton.closest("details");
    if (menu) menu.open = false;
    $("fecha-desde").value = boton.dataset.desde;
    $("fecha-hasta").value = boton.dataset.hasta;
    $("form-periodo").requestSubmit();
  });
});

$("boton-salir").addEventListener("click", () => cerrarSesion("Cerraste sesión."));

/* Tema claro / oscuro de las interfaces internas (se recuerda en este navegador). */
function aplicarTema(tema) {
  document.documentElement.dataset.tema = tema;
  try { localStorage.setItem("dashboard.tema", tema); } catch { /* sin almacenamiento: solo esta vista */ }
  const boton = $("tema-boton");
  boton.setAttribute("aria-pressed", String(tema === "oscuro"));
  boton.title = tema === "oscuro" ? "Cambiar a modo claro" : "Cambiar a modo oscuro";
}

aplicarTema(document.documentElement.dataset.tema === "claro" ? "claro" : "oscuro");

$("tema-boton").addEventListener("click", () => {
  aplicarTema(document.documentElement.dataset.tema === "oscuro" ? "claro" : "oscuro");
  // Las gráficas se vuelven a dibujar con la paleta del tema nuevo.
  const ruta = rutaActual();
  if (ruta && !$("vista-dashboard").hidden) cargarRuta(ruta);
});

/* Arranque: si ya hay una sesión vigente en esta pestaña, entra directo. */
(function iniciar() {
  const sesion = leerSesion();
  if (sesion && !sesionVencida(sesion)) {
    mostrarDashboard(sesion);
  } else {
    if (sesion) sessionStorage.removeItem(CLAVE_SESION);
    mostrarLogin(sesion ? "Tu sesión expiró. Inicia sesión de nuevo." : "");
  }
})();
