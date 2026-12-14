// sensores.js — ViewModel del flujo de sensores (Integrante 1)
// Mantiene el estado de la pantalla (cargando/vacio/error/exito) y la lista.
// Es lógica pura y testeable: recibe un repositorio por inyección, sin DOM.
(function (global) {
  class SensoresViewModel {
    constructor(repo) {
      this.repo = repo;
      this.estado = "inicial"; // inicial | cargando | vacio | error | exito
      this.lista = [];
      this.mensaje = "";
      // Detalle de un sensor: inicial (nada seleccionado) | cargando | error | exito
      this.estadoDetalle = "inicial";
      this.detalle = null;
      this.mensajeDetalle = "";
      // Formulario de creación: inicial | cargando | error | exito
      this.estadoFormulario = "inicial";
      this.mensajeFormulario = "";
    }

    async cargar() {
      this.estado = "cargando";
      this.mensaje = "";
      try {
        const lista = await this.repo.listar();
        this.lista = lista || [];
        this.estado = this.lista.length ? "exito" : "vacio";
      } catch (e) {
        this.estado = "error";
        this.mensaje = e.message || "No se pudieron cargar los sensores.";
      }
      return this.estado;
    }

    async crear(sensor) {
      this.estadoFormulario = "cargando";
      this.mensajeFormulario = "";
      let nuevo;
      try {
        nuevo = await this.repo.crear(sensor);
      } catch (e) {
        this.estadoFormulario = "error";
        this.mensajeFormulario = mensajeDeError(e, "No se pudo crear el sensor.");
        throw e;
      }
      this.estadoFormulario = "exito";
      this.mensajeFormulario = "Sensor creado.";
      await this.cargar();
      return nuevo;
    }

    async eliminar(id) {
      await this.repo.eliminar(id);
      if (this.detalle && String(this.detalle.id) === String(id)) this.limpiarDetalle();
      await this.cargar();
    }

    // Carga el detalle de un sensor y deja el resultado en estadoDetalle.
    // Nunca descarta un error: cualquier fallo (404, red, 403...) termina en "error"
    // con un mensaje visible para la vista.
    async verDetalle(id) {
      this.estadoDetalle = "cargando";
      this.detalle = null;
      this.mensajeDetalle = "";
      try {
        this.detalle = await this.repo.obtener(id);
        this.estadoDetalle = "exito";
      } catch (e) {
        this.estadoDetalle = "error";
        this.mensajeDetalle = mensajeDeError(e, "No se pudo cargar el detalle del sensor.");
      }
      return this.estadoDetalle;
    }

    limpiarDetalle() {
      this.estadoDetalle = "inicial";
      this.detalle = null;
      this.mensajeDetalle = "";
    }

    obtener(id) {
      return this.repo.obtener(id);
    }
  }

  // Traduce un error del repositorio a un mensaje para el usuario.
  function mensajeDeError(e, porDefecto) {
    if (e && e.status === 404) return "El sensor no existe o ya fue eliminado (404).";
    if (e && e.status === 403) return "Permiso insuficiente para esta operación (403).";
    if (e && e.status === undefined) return "No hay conexión con el servidor.";
    return (e && e.message) || porDefecto;
  }

  const api = { SensoresViewModel };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else Object.assign(global, api);
})(typeof self !== "undefined" ? self : globalThis);
