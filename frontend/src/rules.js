// Form helpers shared by the screens with number fields.

// A text field's value as a number; an empty field is NaN, not 0.
export const asNumber = (value) => (value === '' || value === null || value === undefined ? NaN : Number(value))

// A Vuetify rule: a whole number from min to max.
export const intRule = (min, max, message = `From ${min} to ${max}`) => (value) => {
  const n = asNumber(value)
  return (Number.isInteger(n) && n >= min && n <= max) || message
}
