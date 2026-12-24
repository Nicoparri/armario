import { volver } from './volver';

const mockRouter = { canGoBack: jest.fn(), back: jest.fn(), replace: jest.fn(), navigate: jest.fn() };
jest.mock('expo-router', () => ({
  get router() {
    return mockRouter;
  },
}));

it('cierra con atrás, sin alargar el historial; si se ha entrado por su dirección, va al vestidor', () => {
  mockRouter.canGoBack.mockReturnValue(true);
  volver();
  expect(mockRouter.back).toHaveBeenCalledTimes(1);
  mockRouter.canGoBack.mockReturnValue(false);
  volver();
  expect(mockRouter.replace).toHaveBeenCalledWith('/');
  expect(mockRouter.back).toHaveBeenCalledTimes(1);
  expect(mockRouter.navigate).not.toHaveBeenCalled();
});
