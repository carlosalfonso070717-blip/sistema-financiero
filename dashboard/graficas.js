/*
 * Gráficas financieras · Unidad III · Actividad 4
 *
 * Flujo: el dashboard consulta GraphQL con el token de la sesión → el backend
 * valida la empresa y los permisos y calcula los puntos (accountFinancialSeries,
 * companyFinancialSeries, generalBalance) → Chart.js solo los dibuja.
 *
 * Aquí no se suma ni se recalcula ningún total. Los textos decimales del servidor
 * se convierten a Number solo para la posición del punto; las etiquetas, los
 * tooltips y las tablas usan el texto original con dos decimales.
 * Usa las utilidades de app.js: graphql, leerSesion, sesionVencida, cerrarSesion,
 * periodoElegido, formatoDinero, formatoFecha, formatoPeriodo y esNegativo.
 */
"use strict";

(function () {
  const Q_CUENTAS = `
    query CuentasParaGraficar($companyId: ID!) {
      accounts(companyId: $companyId) { id name isActive }
    }`;

  const Q_SERIE_CUENTA = `
    query SerieDeCuenta($accountId: ID!, $from: Date!, $to: Date!) {
      accountFinancialSeries(accountId: $accountId, fromDate: $from, toDate: $to) {
        accountId accountName currency fromDate toDate openingBalance closingBalance
        points { date totalIncome totalExpense net balance }
      }
      accountBalance(accountId: $accountId, fromDate: $from, toDate: $to) {
        totalIncome totalExpense closingBalance isInRed
      }
    }`;

  const Q_COMPARACION = `
    query ComparacionDeCuentas($from: Date!, $to: Date!) {
      generalBalance(fromDate: $from, toDate: $to) {
        currency fromDate toDate closingBalance
        accounts { accountId accountName openingBalance closingBalance isInRed }
      }
    }`;

  const Q_EMPRESA = `
    query SerieDeEmpresa($from: Date!, $to: Date!) {
      companyFinancialSeries(fromDate: $from, toDate: $to) {
        companyId currency fromDate toDate openingBalance closingBalance
        points { date totalIncome totalExpense net balance }
      }
      generalBalance(fromDate: $from, toDate: $to) {
        currency openingBalance totalIncome totalExpense profit closingBalance isInRed accountsInRed
        accounts { accountName isInRed }
      }
    }`;

  const CLAVE_CUENTA = "dashboard.graficas.cuenta";
  // Misma paleta semántica que styles.css (:root).
  // Paletas para el tema claro y el oscuro (html[data-tema]).
  const PALETAS = {
    oscuro: {
      ingreso: "#c6f432", egreso: "#f59e0b", saldo: "#f1f3f5", rojo: "#f87171",
      inicial: "#6b7280", rejilla: "#262b31", cero: "#a9b0b8", texto: "#a9b0b8",
    },
    claro: {
      ingreso: "#4d7c0f", egreso: "#d97706", saldo: "#0f1720", rojo: "#dc2626",
      inicial: "#94a3b8", rejilla: "#e2e6ea", cero: "#4a5560", texto: "#4a5560",
    },
  };
  let COLORES = PALETAS.oscuro;
  const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

  let cuentas = null; // se cargan una vez por sesión
  let consulta = 0;   // descarta respuestas de consultas anteriores

  /* -------------------------------------------------------------- */
  /* Utilidades                                                      */
  /* -------------------------------------------------------------- */

  function fechaCorta(iso) {
    const [, m, d] = String(iso).split("-");
    return `${Number(d)} ${MESES[Number(m) - 1]}`;
  }

  function etiquetaEje(valor) {
    const signo = valor < 0 ? "-" : "";
    return `${signo}$${Math.abs(Math.round(valor)).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",")}`;
  }

  function texto(id, contenido) { $(id).textContent = contenido; }

  function estado(id, mensaje, tipo) {
    const el = $(id);
    el.textContent = mensaje || "";
    el.className = `grafica-estado${tipo ? ` grafica-estado--${tipo}` : ""}`;
    el.hidden = !mensaje;
  }

  function destruir(canvasId) {
    const previa = window.Chart && Chart.getChart($(canvasId));
    if (previa) previa.destroy();
  }

  function rayas(color) {
    // Patrón diagonal: los egresos no dependen solo del color para distinguirse.
    const c = document.createElement("canvas");
    c.width = c.height = 8;
    const ctx = c.getContext("2d");
    ctx.fillStyle = color;
    ctx.globalAlpha = 0.35;
    ctx.fillRect(0, 0, 8, 8);
    ctx.globalAlpha = 1;
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(0, 8); ctx.lineTo(8, 0);
    ctx.moveTo(-2, 2); ctx.lineTo(2, -2);
    ctx.moveTo(6, 10); ctx.lineTo(10, 6);
    ctx.stroke();
    return ctx.createPattern(c, "repeat");
  }

  function comprobacion(id, iguales, mensaje) {
    const el = $(id);
    el.className = `comprobacion ${iguales ? "comprobacion--ok" : "comprobacion--error"}`;
    el.textContent = `${iguales ? "✓" : "✗"} ${mensaje}`;
    el.hidden = false;
  }

  function filasSerie(tbodyId, puntos) {
    $(tbodyId).replaceChildren(...puntos.map((p) => {
      const tr = document.createElement("tr");
      const celdas = [formatoFecha(p.date), p.totalIncome, p.totalExpense, p.net, p.balance];
      celdas.forEach((valor, i) => {
        const td = document.createElement("td");
        td.textContent = i === 0 ? valor : formatoDinero(valor);
        if (i) td.className = "num";
        if (i >= 3 && esNegativo(valor)) td.classList.add("valor-rojo");
        tr.append(td);
      });
      return tr;
    }));
  }

  function sesionValida() {
    const sesion = leerSesion();
    if (!sesion || sesionVencida(sesion)) {
      cerrarSesion("Tu sesión expiró. Inicia sesión de nuevo.");
      return null;
    }
    return sesion;
  }

  function mensajeError(error) {
    if (error.code === "UNAUTHENTICATED") {
      cerrarSesion("Tu sesión no es válida o ya venció. Inicia sesión de nuevo.");
      return null;
    }
    if (error.code === "MEMBERSHIP_NOT_FOUND") {
      cerrarSesion("Tu acceso a esta empresa ya no está activo.");
      return null;
    }
    if (error.code === "PERMISSION_DENIED") {
      return "Tu rol no tiene permiso para ver las gráficas (se requiere leer cuentas y movimientos).";
    }
    if (error.code === "ACCOUNT_NOT_FOUND") return "La cuenta no está disponible para tu empresa.";
    return error.message;
  }

  /* -------------------------------------------------------------- */
  /* Configuración común de Chart.js                                 */
  /* -------------------------------------------------------------- */

  function configurarChart() {
    if (!window.Chart) return;
    // La paleta sigue al tema activo; se vuelve a leer en cada dibujo.
    COLORES = PALETAS[document.documentElement.dataset.tema === "claro" ? "claro" : "oscuro"];
    Chart.defaults.font.family = "'Inter', system-ui, sans-serif";
    Chart.defaults.font.size = 12;
    Chart.defaults.color = COLORES.texto;
    Chart.defaults.animation = false; // sin animaciones: se comparan valores, no efectos
  }

  function ejeDinero(titulo, extra = {}) {
    return {
      title: { display: true, text: titulo, font: { weight: "600" } },
      ticks: { callback: (v) => etiquetaEje(v) },
      grid: { color: (ctx) => (ctx.tick && ctx.tick.value === 0 ? COLORES.cero : COLORES.rejilla),
              lineWidth: (ctx) => (ctx.tick && ctx.tick.value === 0 ? 1.5 : 1) },
      ...extra,
    };
  }

  function graficaCombinada(canvasId, serie, nombreSaldo) {
    configurarChart();
    destruir(canvasId);
    const puntos = serie.points;
    const crudo = {
      Ingresos: puntos.map((p) => p.totalIncome),
      Egresos: puntos.map((p) => p.totalExpense),
      [nombreSaldo]: puntos.map((p) => p.balance),
    };
    const saldo = puntos.map((p) => Number(p.balance));
    const rojoSi = (v) => (v < 0 ? COLORES.rojo : COLORES.saldo);

    return new Chart($(canvasId), {
      data: {
        labels: puntos.map((p) => fechaCorta(p.date)),
        datasets: [
          {
            type: "bar", label: "Ingresos", yAxisID: "y", order: 2,
            data: puntos.map((p) => Number(p.totalIncome)),
            backgroundColor: COLORES.ingreso, borderRadius: 4, maxBarThickness: 26,
          },
          {
            type: "bar", label: "Egresos", yAxisID: "y", order: 3,
            data: puntos.map((p) => Number(p.totalExpense)),
            backgroundColor: rayas(COLORES.egreso), borderColor: COLORES.egreso, borderWidth: 1.5,
            borderRadius: 4, maxBarThickness: 26,
          },
          {
            type: "line", label: nombreSaldo, yAxisID: "y", order: 1,
            data: saldo, borderColor: COLORES.saldo, borderWidth: 3, tension: 0,
            pointStyle: "rectRot", pointRadius: 4, pointHoverRadius: 6,
            pointBackgroundColor: saldo.map(rojoSi), pointBorderColor: saldo.map(rojoSi),
            // El tramo de la línea que queda bajo cero se dibuja en rojo.
            segment: { borderColor: (ctx) => (ctx.p1.parsed.y < 0 ? COLORES.rojo : undefined) },
          },
        ],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { position: "top",
                    labels: { boxWidth: 18, padding: 18, sort: (a, b) => a.datasetIndex - b.datasetIndex } },
          tooltip: {
            callbacks: {
              title: (items) => formatoFecha(puntos[items[0].dataIndex].date),
              label: (item) => ` ${item.dataset.label}: ${formatoDinero(crudo[item.dataset.label][item.dataIndex])} MXN`,
            },
          },
        },
        scales: {
          x: { title: { display: true, text: "Día del período (UTC)", font: { weight: "600" } },
               grid: { display: false } },
          // Un solo eje en MXN para barras y línea: el cero es el mismo para todo,
          // así un saldo negativo se ve debajo de la línea del cero.
          y: ejeDinero("Importe (MXN)", { beginAtZero: true }),
        },
      },
    });
  }

  /* -------------------------------------------------------------- */
  /* Vista Por cuenta                                                */
  /* -------------------------------------------------------------- */

  async function cargarCuentas(sesion) {
    if (cuentas) return cuentas;
    const datos = await graphql(Q_CUENTAS, { companyId: sesion.payload.companyId }, sesion.token);
    // Orden estable por nombre; las opciones salen de accounts (empresa de la sesión).
    cuentas = datos.accounts.slice().sort((a, b) => a.name.localeCompare(b.name, "es"));
    const selector = $("gc-cuenta");
    const elegida = sessionStorage.getItem(CLAVE_CUENTA);
    selector.replaceChildren(...cuentas.map((c) => {
      const op = document.createElement("option");
      op.value = c.id;
      op.textContent = c.isActive ? c.name : `${c.name} (inactiva)`;
      return op;
    }));
    if (cuentas.some((c) => c.id === elegida)) selector.value = elegida;
    return cuentas;
  }

  function cifra(titulo, valor, rojo) {
    const div = document.createElement("div");
    div.className = `cifra${rojo ? " cifra--rojo" : ""}`;
    const p = document.createElement("p");
    p.textContent = titulo;
    const strong = document.createElement("strong");
    strong.textContent = valor;
    div.append(p, strong);
    return div;
  }

  async function vistaCuenta() {
    const sesion = sesionValida();
    if (!sesion) return;
    const periodo = periodoElegido();
    if (!periodo) return limpiar();
    const id = ++consulta;

    $("gc-error").hidden = true;
    estado("gc-estado", "Cargando la serie de la cuenta…");
    estado("gcomp-estado", "Cargando la comparación de cuentas…");
    $("gc-comprobacion").hidden = true;
    $("gcomp-comprobacion").hidden = true;
    $("gc-datos").hidden = true;

    try {
      const lista = await cargarCuentas(sesion);
      if (id !== consulta) return;
      if (!lista.length) {
        destruir("gc-canvas"); destruir("gcomp-canvas");
        $("gc-cifras").replaceChildren();
        estado("gc-estado", "La empresa no tiene cuentas registradas. Crea una en Administración → Cuentas.", "vacio");
        estado("gcomp-estado", "Sin cuentas para comparar.", "vacio");
        return;
      }
      sessionStorage.setItem(CLAVE_CUENTA, $("gc-cuenta").value);
      const [serie, comparacion] = await Promise.all([
        graphql(Q_SERIE_CUENTA, { accountId: $("gc-cuenta").value, ...periodo }, sesion.token),
        graphql(Q_COMPARACION, periodo, sesion.token),
      ]);
      if (id !== consulta) return;
      pintarCuenta(serie.accountFinancialSeries, serie.accountBalance);
      pintarComparacion(comparacion.generalBalance);
    } catch (error) {
      if (id !== consulta) return;
      const mensaje = mensajeError(error);
      if (mensaje === null) return;
      // Rechazo del API: no queda ningún dato anterior a la vista.
      destruir("gc-canvas"); destruir("gcomp-canvas");
      $("gc-cifras").replaceChildren();
      texto("gc-subtitulo", "—"); texto("gcomp-subtitulo", "—");
      estado("gc-estado", "Sin datos: la consulta fue rechazada por el servidor.", "error");
      estado("gcomp-estado", "Sin datos: la consulta fue rechazada por el servidor.", "error");
      texto("gc-error", `No se pudieron cargar las gráficas: ${mensaje}`);
      $("gc-error").hidden = false;
    }
  }

  function pintarCuenta(serie, balance) {
    const periodoTexto = formatoPeriodo(serie.fromDate, serie.toDate);
    texto("periodo-etiqueta", periodoTexto);
    texto("moneda", serie.currency);
    texto("gc-subtitulo", `${serie.accountName} · ${periodoTexto} · ${serie.currency} · un punto por día`);
    $("gc-cifras").replaceChildren(
      cifra("Saldo inicial", formatoDinero(serie.openingBalance), esNegativo(serie.openingBalance)),
      cifra("Ingresos del período", formatoDinero(balance.totalIncome)),
      cifra("Egresos del período", formatoDinero(balance.totalExpense)),
      cifra(balance.isInRed ? "Saldo final · números rojos" : "Saldo final",
            formatoDinero(serie.closingBalance), balance.isInRed),
    );

    const sinMovimientos = serie.points.every((p) => p.totalIncome === "0.00" && p.totalExpense === "0.00");
    estado("gc-estado", sinMovimientos
      ? `La cuenta no tuvo movimientos en el período: cada día vale 0.00 y el saldo se conserva en ${formatoDinero(serie.closingBalance)}.`
      : "", sinMovimientos ? "vacio" : null);
    graficaCombinada("gc-canvas", serie, "Saldo acumulado");

    const ultimo = serie.points[serie.points.length - 1].balance;
    comprobacion("gc-comprobacion", ultimo === balance.closingBalance,
      `Último punto de la línea: ${formatoDinero(ultimo)} · accountBalance.closingBalance: ${formatoDinero(balance.closingBalance)}`);
    filasSerie("gc-filas", serie.points);
    $("gc-datos").hidden = false;
  }

  function pintarComparacion(general) {
    configurarChart();
    destruir("gcomp-canvas");
    const lista = general.accounts; // ya vienen en orden estable (accountId)
    texto("gcomp-subtitulo",
      `Saldo inicial y saldo final de cada cuenta · ${formatoPeriodo(general.fromDate, general.toDate)} · ${general.currency}`);
    if (!lista.length) {
      estado("gcomp-estado", "Sin cuentas para comparar.", "vacio");
      return;
    }
    estado("gcomp-estado", "");
    $("gcomp-lienzo").style.height = `${Math.max(220, 70 * lista.length + 90)}px`;
    const finales = lista.map((c) => Number(c.closingBalance));
    const crudo = {
      "Saldo inicial": lista.map((c) => c.openingBalance),
      "Saldo final": lista.map((c) => c.closingBalance),
    };

    new Chart($("gcomp-canvas"), {
      type: "bar",
      data: {
        labels: lista.map((c) => (c.isInRed ? `${c.accountName} · en rojo` : c.accountName)),
        datasets: [
          { label: "Saldo inicial", data: lista.map((c) => Number(c.openingBalance)),
            backgroundColor: rayas(COLORES.inicial), borderColor: COLORES.inicial, borderWidth: 1.5,
            borderRadius: 4, maxBarThickness: 22 },
          { label: "Saldo final", data: finales,
            backgroundColor: finales.map((v) => (v < 0 ? COLORES.rojo : COLORES.saldo)),
            borderRadius: 4, maxBarThickness: 22 },
        ],
      },
      options: {
        indexAxis: "y", responsive: true, maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: {
            position: "top",
            labels: {
              boxWidth: 18, padding: 18,
              // Leyenda con el tercer significado: rojo = saldo final negativo.
              generateLabels: (chart) => [
                ...Chart.defaults.plugins.legend.labels.generateLabels(chart).map((l) =>
                  (l.text === "Saldo final" ? { ...l, fillStyle: COLORES.saldo, strokeStyle: COLORES.saldo } : l)),
                { text: "Saldo final negativo", fillStyle: COLORES.rojo, strokeStyle: COLORES.rojo,
                  lineWidth: 0, hidden: false, datasetIndex: -1 },
              ],
            },
            onClick: () => {}, // las series no se ocultan: siempre se comparan las dos
          },
          tooltip: {
            callbacks: {
              label: (item) => ` ${item.dataset.label}: ${formatoDinero(crudo[item.dataset.label][item.dataIndex])} MXN`,
            },
          },
        },
        scales: {
          x: ejeDinero("Saldo (MXN)"),
          y: { grid: { display: false }, ticks: { font: { weight: "600" } } },
        },
      },
    });

    // Las barras salen de generalBalance.accounts; su suma debe ser el cierre general.
    const suma = lista.reduce((acc, c) => acc + Math.round(Number(c.closingBalance) * 100), 0);
    const cierre = Math.round(Number(general.closingBalance) * 100);
    const enRojo = lista.filter((c) => c.isInRed).map((c) => c.accountName);
    comprobacion("gcomp-comprobacion", suma === cierre,
      `Suma de los saldos finales de las ${lista.length} cuentas = generalBalance.closingBalance: ${formatoDinero(general.closingBalance)}` +
      (enRojo.length ? ` · En rojo: ${enRojo.join(", ")}` : " · Ninguna cuenta en rojo"));
  }

  /* -------------------------------------------------------------- */
  /* Vista Empresa                                                   */
  /* -------------------------------------------------------------- */

  async function vistaEmpresa() {
    const sesion = sesionValida();
    if (!sesion) return;
    const periodo = periodoElegido();
    if (!periodo) return limpiar();
    const id = ++consulta;

    $("ge-error").hidden = true;
    $("ge-comprobacion").hidden = true;
    $("ge-datos").hidden = true;
    estado("ge-estado", "Cargando la serie de la empresa…");
    try {
      const datos = await graphql(Q_EMPRESA, periodo, sesion.token);
      if (id !== consulta) return;
      pintarEmpresa(datos.companyFinancialSeries, datos.generalBalance);
    } catch (error) {
      if (id !== consulta) return;
      const mensaje = mensajeError(error);
      if (mensaje === null) return;
      destruir("ge-canvas");
      $("ge-indicadores").replaceChildren();
      texto("ge-subtitulo", "—");
      estado("ge-estado", "Sin datos: la consulta fue rechazada por el servidor.", "error");
      texto("ge-error", `No se pudo cargar la gráfica de la empresa: ${mensaje}`);
      $("ge-error").hidden = false;
    }
  }

  function indicador(titulo, valor, campo, clase) {
    const art = document.createElement("article");
    art.className = `indicador${clase ? ` indicador--${clase}` : ""}${/^[-$\d]/.test(valor) ? "" : " indicador--texto"}`;
    const p = document.createElement("p");
    p.className = "indicador__nombre";
    p.textContent = titulo;
    const strong = document.createElement("strong");
    strong.className = "indicador__valor";
    strong.textContent = valor;
    const code = document.createElement("code");
    code.textContent = campo;
    art.append(p, strong, code);
    return art;
  }

  function pintarEmpresa(serie, general) {
    const periodoTexto = formatoPeriodo(serie.fromDate, serie.toDate);
    texto("periodo-etiqueta", periodoTexto);
    texto("moneda", serie.currency);
    texto("ge-subtitulo", `Todas las cuentas · ${periodoTexto} · ${serie.currency} · un punto por día`);

    const rojas = general.accounts.filter((a) => a.isInRed).map((a) => a.accountName);
    $("ge-indicadores").replaceChildren(
      indicador("Saldo inicial", formatoDinero(general.openingBalance), "openingBalance"),
      indicador("Ingresos", formatoDinero(general.totalIncome), "totalIncome", "ingreso"),
      indicador("Egresos", formatoDinero(general.totalExpense), "totalExpense", "egreso"),
      indicador("Profit", formatoDinero(general.profit), "profit", esNegativo(general.profit) ? "rojo" : null),
      indicador("Saldo final", formatoDinero(general.closingBalance), "closingBalance", general.isInRed ? "rojo" : "final"),
      indicador("Estado general", general.isInRed ? "En números rojos" : "Sin números rojos", "isInRed",
                general.isInRed ? "rojo" : "ok"),
      indicador("Cuentas en rojo", `${general.accountsInRed}${rojas.length ? ` · ${rojas.join(", ")}` : ""}`,
                "accountsInRed", general.accountsInRed ? "rojo" : "ok"),
    );

    const sinMovimientos = serie.points.every((p) => p.totalIncome === "0.00" && p.totalExpense === "0.00");
    estado("ge-estado", sinMovimientos
      ? `La empresa no tuvo movimientos en el período: cada día vale 0.00 y el saldo se conserva en ${formatoDinero(serie.closingBalance)}.`
      : "", sinMovimientos ? "vacio" : null);
    graficaCombinada("ge-canvas", serie, "Saldo general acumulado");

    const ultimo = serie.points[serie.points.length - 1].balance;
    const iguales = ultimo === general.closingBalance && serie.openingBalance === general.openingBalance;
    comprobacion("ge-comprobacion", iguales,
      `La línea parte de generalBalance.openingBalance (${formatoDinero(general.openingBalance)}) ` +
      `y su último punto (${formatoDinero(ultimo)}) es generalBalance.closingBalance (${formatoDinero(general.closingBalance)})`);
    filasSerie("ge-filas", serie.points);
    $("ge-datos").hidden = false;
  }

  /* -------------------------------------------------------------- */
  /* Integración con app.js                                          */
  /* -------------------------------------------------------------- */

  function limpiar() {
    // Nunca se deja una gráfica de un período o de una sesión anterior.
    consulta++;
    ["gc-canvas", "gcomp-canvas", "ge-canvas"].forEach(destruir);
    ["gc-cifras", "ge-indicadores", "gc-filas", "ge-filas"].forEach((id) => $(id).replaceChildren());
    ["gc-estado", "gcomp-estado", "ge-estado"].forEach((id) => estado(id, ""));
    ["gc-error", "ge-error", "gc-comprobacion", "gcomp-comprobacion", "ge-comprobacion",
     "gc-datos", "ge-datos"].forEach((id) => { $(id).hidden = true; });
    ["gc-subtitulo", "gcomp-subtitulo", "ge-subtitulo"].forEach((id) => texto(id, "—"));
  }

  $("gc-cuenta").addEventListener("change", vistaCuenta);

  window.Graficas = {
    cargar(ruta) {
      if (!window.Chart) {
        texto(ruta === "graficas-cuenta" ? "gc-error" : "ge-error",
          "No se cargó la biblioteca de gráficas (dashboard/vendor/chart.umd.min.js).");
        $(ruta === "graficas-cuenta" ? "gc-error" : "ge-error").hidden = false;
        return;
      }
      if (ruta === "graficas-cuenta") vistaCuenta();
      else vistaEmpresa();
    },
    limpiar() {
      cuentas = null;
      $("gc-cuenta").replaceChildren();
      limpiar();
    },
  };
})();
