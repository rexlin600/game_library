export function createUiShell(state) {
  const { ref } = state;
  const showAddDrawer = ref(false);
  const showAddHardwareDrawer = ref(false);
  const showGameCalibrationDrawer = ref(false);
  const showHardwareCalibrationDrawer = ref(false);
  const showGuideScrapeDrawer = ref(false);
  const closeAllDrawers = () => {
    showAddDrawer.value = false;
    showAddHardwareDrawer.value = false;
    showGameCalibrationDrawer.value = false;
    showHardwareCalibrationDrawer.value = false;
    showGuideScrapeDrawer.value = false;
  };
  return {
    showAddDrawer,
    showAddHardwareDrawer,
    showGameCalibrationDrawer,
    showHardwareCalibrationDrawer,
    showGuideScrapeDrawer,
    closeAllDrawers,
  };
}
