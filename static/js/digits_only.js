// Inputs with the "digits-only" class take only whole numbers: the digits 0-9, no commas, dots or minus signs.
// Their pattern="[0-9]*" makes the browser refuse to submit the form while one is wrong; this turns the field red as
// soon as it is. The value is never changed silently: dropping the comma of "50,5" would leave "505", another route.
// The server checks again.
$(document).on("input", "input.digits-only", function () {
  $(this).toggleClass("is-invalid", !/^[0-9]*$/.test(this.value));
});
