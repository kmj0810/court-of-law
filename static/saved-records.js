document.querySelectorAll('[data-delete-dialog]').forEach((button) => {
  button.addEventListener('click', () => {
    document.getElementById(button.dataset.deleteDialog).showModal();
  });
});
