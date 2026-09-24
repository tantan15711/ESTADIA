import PlaneacionCuatrimestralForm from './PlaneacionCuatrimestralForm';
import CapacitacionAnualForm from './CapacitacionAnualForm';
import InformeTrimestralForm from '../informe-trimestral/legacy/InformeTrimestralForm';

// Los codigos deben coincidir con FormDefinition.code. El schema no genera la UI:
// cada formato nuevo necesita registrar aqui su componente controlado.
export const formComponents = {
  'planeacion-cuatrimestral': PlaneacionCuatrimestralForm,
  'capacitacion-anual': CapacitacionAnualForm,
  'informe-trimestral': InformeTrimestralForm,
};
