// detalle.test.js — Pruebas de la lógica de presentación del detalle y del formulario.
// Incluye la prueba de regresión del hallazgo de depuración: al pulsar "Ver" sobre
// un sensor que ya no existe (404) o sin conexión, el error se descartaba y la
// pantalla no mostraba nada. Ahora el ViewModel debe quedar en estado "error"
// con un mensaje visible.
// Ejecutar: node --test "frontend/tests/*.test.js"
const test = require("node:test");
const assert = require("node:assert");
const { SensoresViewModel } = require("../js/sensores.js");
const { ApiError } = require("../js/api.js");

test("ver el detalle de un sensor inexistente (404) deja el detalle en 'error' con mensaje", async () => {
  // Arrange
  const repoFake = {
    obtener: async () => {
      throw new ApiError(404, "recurso_inexistente", "No existe");
    },
  };
  const vm = new SensoresViewModel(repoFake);

  // Act
  const estado = await vm.verDetalle(99);

  // Assert
  assert.strictEqual(estado, "error");
  assert.strictEqual(vm.detalle, null);
  assert.match(vm.mensajeDetalle, /404/);
});

test("ver el detalle sin conexión con el servidor deja el detalle en 'error'", async () => {
  // Arrange
  const repoFake = {
    obtener: async () => {
      throw new TypeError("Failed to fetch");
    },
  };
  const vm = new SensoresViewModel(repoFake);

  // Act
  await vm.verDetalle(1);

  // Assert
  assert.strictEqual(vm.estadoDetalle, "error");
  assert.strictEqual(vm.mensajeDetalle, "No hay conexión con el servidor.");
});

test("ver el detalle de un sensor existente deja el detalle en 'exito' con sus datos", async () => {
  // Arrange
  const sensor = { id: 1, nombre: "Sonda A", ubicacion: "Parcela A", profundidad_cm: 15 };
  const repoFake = { obtener: async (id) => ({ ...sensor, id: Number(id) }) };
  const vm = new SensoresViewModel(repoFake);

  // Act
  await vm.verDetalle("1");

  // Assert
  assert.strictEqual(vm.estadoDetalle, "exito");
  assert.deepStrictEqual(vm.detalle, sensor);
});

test("crear con error del backend deja el formulario en 'error' y no recarga la lista", async () => {
  // Arrange
  let listados = 0;
  const repoFake = {
    crear: async () => {
      throw new ApiError(400, "entrada_invalida", "profundidad_cm fuera de rango");
    },
    listar: async () => {
      listados += 1;
      return [];
    },
  };
  const vm = new SensoresViewModel(repoFake);

  // Act
  await assert.rejects(() => vm.crear({ nombre: "A", ubicacion: "B", profundidad_cm: -1 }));

  // Assert
  assert.strictEqual(vm.estadoFormulario, "error");
  assert.strictEqual(vm.mensajeFormulario, "profundidad_cm fuera de rango");
  assert.strictEqual(listados, 0);
});
