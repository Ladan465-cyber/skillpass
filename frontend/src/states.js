// [name, latitude, longitude]: approximate state-capital coordinates for the bubble map
export const STATES = [
  ['Abia',5.12,7.49],['Adamawa',9.33,12.46],['Akwa Ibom',5.03,7.93],['Anambra',6.21,7.07],['Bauchi',10.31,9.84],['Bayelsa',4.92,6.26],
  ['Benue',7.73,8.53],['Borno',11.85,13.15],['Cross River',4.96,8.33],['Delta',6.20,6.73],['Ebonyi',6.32,8.11],['Edo',6.34,5.63],
  ['Ekiti',7.62,5.22],['Enugu',6.44,7.50],['FCT',9.07,7.40],['Gombe',10.29,11.17],['Imo',5.48,7.03],['Jigawa',11.75,9.34],
  ['Kaduna',10.52,7.44],['Kano',12.00,8.52],['Katsina',12.99,7.60],['Kebbi',12.45,4.20],['Kogi',7.80,6.74],['Kwara',8.50,4.55],
  ['Lagos',6.52,3.38],['Nasarawa',8.49,8.52],['Niger',9.61,6.55],['Ogun',7.16,3.35],['Ondo',7.25,5.19],['Osun',7.77,4.56],
  ['Oyo',7.38,3.95],['Plateau',9.93,8.89],['Rivers',4.82,7.03],['Sokoto',13.06,5.24],['Taraba',8.89,11.36],['Yobe',11.75,11.96],['Zamfara',12.17,6.66]
]
const ALIAS = { abuja: 'FCT', 'fct abuja': 'FCT', 'federal capital territory': 'FCT', 'abuja fct': 'FCT' }
export const normState = raw => {
  const k = String(raw || '').toLowerCase().replace(/ state$/, '').trim()
  return ALIAS[k] || STATES.find(s => s[0].toLowerCase() === k)?.[0] || null
}
