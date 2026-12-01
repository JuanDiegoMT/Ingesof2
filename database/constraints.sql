-- =====================================================================
-- AgroDecide — Reglas de integridad transversales (PostgreSQL)
-- Constraints que abarcan varias filas/tablas y no caben como CHECK
-- de columna; se implementan con triggers deterministas a nivel de BD.
-- Uso:  psql -d agrodecide -f database/constraints.sql
-- =====================================================================

BEGIN;

-- Regla (spec §15): la suma de asignaciones de una transacción no puede
-- exceder el monto original de la transacción.
CREATE OR REPLACE FUNCTION fin.verificar_asignaciones()
RETURNS TRIGGER AS $$
DECLARE
    v_transaction_id BIGINT := COALESCE(NEW.transaction_id, OLD.transaction_id);
    v_monto    NUMERIC(16,2);
    v_asignado NUMERIC(16,2);
BEGIN
    SELECT amount INTO v_monto
      FROM fin.financial_transactions
     WHERE transaction_id = v_transaction_id;

    SELECT COALESCE(SUM(allocated_amount), 0) INTO v_asignado
      FROM fin.transaction_allocations
     WHERE transaction_id = v_transaction_id;

    IF v_asignado > v_monto THEN
        RAISE EXCEPTION 'Las asignaciones (%) exceden el monto de la transacción (%).',
            v_asignado, v_monto
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE CONSTRAINT TRIGGER trg_asignaciones_no_exceden
    AFTER INSERT OR UPDATE ON fin.transaction_allocations
    DEFERRABLE INITIALLY IMMEDIATE
    FOR EACH ROW EXECUTE FUNCTION fin.verificar_asignaciones();

-- Regla (spec §16): un movimiento de inventario de salida no puede dejar
-- el stock (entradas - salidas) de ese producto/bodega en negativo.
CREATE OR REPLACE FUNCTION inv.verificar_stock()
RETURNS TRIGGER AS $$
DECLARE
    v_dir   TEXT;
    v_stock NUMERIC(14,4);
BEGIN
    SELECT movement_direction INTO v_dir
      FROM inv.inventory_movement_types
     WHERE movement_type_id = NEW.movement_type_id;

    IF v_dir = 'out' THEN
        SELECT COALESCE(SUM(CASE WHEN t.movement_direction = 'in'  THEN m.quantity
                                 WHEN t.movement_direction = 'out' THEN -m.quantity END), 0)
          INTO v_stock
          FROM inv.inventory_movements m
          JOIN inv.inventory_movement_types t ON t.movement_type_id = m.movement_type_id
         WHERE m.warehouse_id = NEW.warehouse_id
           AND m.product_id   = NEW.product_id;

        IF v_stock < 0 THEN
            RAISE EXCEPTION 'Stock insuficiente: el movimiento dejaría % en negativo (%).',
                NEW.product_id, v_stock
                USING ERRCODE = 'check_violation';
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_stock_no_negativo
    AFTER INSERT ON inv.inventory_movements
    FOR EACH ROW EXECUTE FUNCTION inv.verificar_stock();

COMMIT;
