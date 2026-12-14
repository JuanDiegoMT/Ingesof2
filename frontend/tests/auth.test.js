// auth.test.js — Pruebas unitarias de la lógica de presentación (Integrante 2)
// Verifican el ViewModel sin red, usando un repositorio doble (fake).
// Ejecutar: node --test frontend/tests/
const test = require("node:test");
const assert = require("node:assert");
const { SensoresViewModel } = require("../js/sensores.js");

test("una lista vacía produce el estado 'vacio'", async () => {
  const repoFake = { listar: async () => [] };
  const vm = new SensoresViewModel(repoFake);
  await vm.cargar();
  assert.strictEqual(vm.estado, "vacio");
});

test("un error de red produce el estado 'error'", async () => {
  const repoFake = {
    listar: async () => {
      throw new Error("fallo de red");
    },
  };
  const vm = new SensoresViewModel(repoFake);
  await vm.cargar();
  assert.strictEqual(vm.estado, "error");
  assert.strictEqual(vm.mensaje, "fallo de red");
});

test("una lista con datos produce el estado 'exito'", async () => {
  const repoFake = { listar: async () => [{ id: 1, nombre: "Sonda A" }] };
  const vm = new SensoresViewModel(repoFake);
  await vm.cargar();
  assert.strictEqual(vm.estado, "exito");
  assert.strictEqual(vm.lista.length, 1);
});

test("un login con credenciales incorrectas (401) deja AuthService en 'error' sin token", async () => {
  // Arrange
  const { AuthService } = require("../js/auth.js");
  const { ApiError } = require("../js/api.js");
  let tokenGuardado = "sin-cambios";
  const httpFake = {
    post: async () => {
      throw new ApiError(401, "credenciales_invalidas", "El correo o la contraseña es incorrecto.");
    },
    setToken: (t) => {
      tokenGuardado = t;
    },
  };
  const auth = new AuthService(httpFake);

  // Act
  await assert.rejects(() => auth.iniciarSesion("agricultor@example.invalid", "incorrecta-1234"));

  // Assert
  assert.strictEqual(auth.estado, "error");
  assert.strictEqual(auth.mensaje, "Correo o contraseña incorrectos.");
  assert.strictEqual(tokenGuardado, "sin-cambios");
});
