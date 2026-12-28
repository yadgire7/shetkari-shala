// Every word and link on the page. Marathi first; English only in the brand name.
// Only numbers and links the channel owner supplied. No invented stats or quotes.

export const links = {
  youtube: 'https://www.youtube.com/@shetkarishalaMH',
  whatsapp: 'https://whatsapp.com/channel/0029Vb9XoMeCBtxALIaPTG0G',
  facebook: 'https://www.facebook.com/profile.php?id=61597424669161',
  prices: 'https://bajarbhav.shetkarishala.com/',
  weather: 'https://havaman.shetkarishala.com/',
} as const;

export const site = {
  name: 'शेतकरी शाळा',
  nameLatin: 'Shetkari Shala',
  title: 'शेतकरी शाळा | रोज एक मराठी शेती व्हिडिओ',
  description:
    'महाराष्ट्रातील शेतकऱ्यांसाठी रोज एक मराठी व्हिडिओ. पीक, कीड, रोग, बाजारभाव आणि हवामान यांची माहिती तुमच्या भाषेत.',
  shareAlt: 'ओंजळीत सोयाबीन घेतलेला हसरा शेतकरी. शेतकऱ्याची शाळा, शेतातच.',
} as const;

export const ui = {
  skip: 'मुख्य मजकुराकडे जा',
  nav: 'मुख्य दुवे',
  top: 'शेतकरी शाळा, पानाच्या सुरुवातीला जा',
  youtube: 'YouTube',
  whatsapp: 'WhatsApp',
  pause: 'हालचाल थांबवा',
  resume: 'हालचाल सुरू करा',
  play: 'व्हिडिओ पहा',
} as const;

export const hero = {
  label: 'सुरुवात',
  headline: ['शेतकऱ्याची शाळा,', 'शेतातच.'],
  sub: 'रोज एक मराठी व्हिडिओ. पीक, कीड, रोग, बाजारभाव, हवामान.',
  cue: 'खाली स्क्रोल करा',
} as const;

export const question = {
  label: 'शेतकऱ्याचे प्रश्न',
  lines: ['कोणतं पीक घ्यावं?', 'फवारणी कधी करावी?', 'भाव मिळेल का?'],
} as const;

export const sprout = {
  label: 'उत्तरं मराठीत',
  headline: ['उत्तरं आता मराठीत,', 'तुमच्या भाषेत.'],
  // Confirmed by the channel owner on 27 Dec 2026. Update 100 as videos are added.
  stats: [
    { before: '', value: 100, after: '+', label: 'व्हिडिओ' },
    { before: 'रोज ', value: 1, after: '', label: 'नवीन धडा' },
    { before: '', value: 10, after: '', label: 'विषय-याद्या' },
  ],
} as const;

/** The channel's 10 playlists, with their own names. `cover` is a file in /public/topics. */
const playlist = (id: string) => `https://www.youtube.com/playlist?list=${id}`;
export const topics = {
  label: 'विषय',
  headline: 'तुमचा विषय निवडा.',
  action: 'YouTube वर पहा',
  cards: [
    { cover: 'basics', title: 'सुरुवात करा: शेतीची मूलभूत माहिती', href: playlist('PLQ3nV3GIRxAc') },
    { cover: 'pulses', title: 'डाळी व कडधान्ये', href: playlist('PLGpUgRTPOBAA') },
    { cover: 'vegetables', title: 'भाजीपाला', href: playlist('PLXYNpiQCKCnw') },
    { cover: 'fruit', title: 'फळपिके', href: playlist('PLCWI6ZD6236g') },
    { cover: 'cereals', title: 'तृणधान्ये व भरडधान्ये', href: playlist('PLMQ9cpw9tptY') },
    { cover: 'oilseeds', title: 'तेलबिया, मसाला व नगदी पिके', href: playlist('PLXVs1fYkQG8s') },
    { cover: 'pests', title: 'रोग व कीड व्यवस्थापन', href: playlist('PLCeP4P_4kbAc') },
    { cover: 'soil-water', title: 'माती, पाणी व सिंचन', href: playlist('PLZAzMtIK9HBQ') },
    { cover: 'methods', title: 'शेती तंत्रज्ञान व व्यवस्थापन', href: playlist('PLPLOlBDME32Y') },
    { cover: 'schemes', title: 'सरकारी योजना, विमा व बाजार', href: playlist('PLYdNgRZpmJ2Q') },
  ],
} as const;

export const problem = {
  label: 'कीड आणि योग्य माहिती',
  headline: ['कीड आली की नुकसान थांबत नाही.', 'पण योग्य माहितीने थांबतं.'],
  formulaTitle: 'प्रश्न असा विचारा',
  // `example` repeats what the farmer says in the sample chat.
  formula: [
    { part: 'तुमचा जिल्हा', example: 'नाशिक' },
    { part: 'पीक', example: 'कांदा' },
    { part: 'अवस्था', example: 'पात वाढ' },
    { part: 'लक्षणे', example: 'चंदेरी पाने' },
  ],
  answer: 'उत्तर',
  // A sample written by the channel owner, not a real farmer. Keep the label.
  sample: 'नमुना संभाषण',
  farmer: 'शेतकरी',
  chat: [
    { from: 'farmer', text: 'नमस्कार, मी नाशिक जिल्ह्यातून. कांदा पात वाढीच्या अवस्थेत आहे, पण पाने चंदेरी व्हायला लागली आहेत. काय झालं असेल?' },
    { from: 'school', text: 'नमस्कार! पाने चंदेरी होणं हे फुलकिड्यांचं लक्षण असू शकतं. आधी पानाची खालची बाजू तपासा, तिथे लहान किडे दिसतात का?' },
    { from: 'farmer', text: 'हो, खालच्या बाजूला लहान किडे दिसत आहेत.' },
    { from: 'school', text: 'मग आधी आमचा कांदा फुलकिडे व्हिडिओ पहा, त्यात ओळख आणि नियंत्रण दोन्ही दिलं आहे. फवारणीपूर्वी स्थानिक कृषी केंद्राचा सल्ला घ्या, आणि 3-4 दिवसांनी पानांमध्ये फरक पडला का ते सांगा.' },
  ],
  video: {
    title: 'कांद्याची पाने चंदेरी झाली का?',
    cover: 'onion-thrips',
    href: 'https://www.youtube.com/watch?v=FX0FWpjaa20',
  },
} as const;

export const daily = {
  label: 'रोजची माहिती',
  headline: 'रोजची माहिती, एका ठिकाणी.',
  picker: 'तुमचा जिल्हा निवडा',
  district: 'nashik', // shown until the visitor picks another
  loading: 'माहिती घेत आहे…',
  failed: 'सध्या ताजी माहिती इथे दिसत नाही. ती खालील दुव्यावर पहा.',
  prices: {
    title: 'बाजारभाव',
    text: 'तुमच्या जिल्ह्यातील बाजार समित्यांचे भाव.',
    unit: 'प्रचलित भाव, रु./क्विंटल',
    updated: 'शेवटचे अद्ययावत:',
    source: 'स्रोत: AGMARKNET',
    link: 'जिल्ह्याचे सर्व भाव पहा',
  },
  weather: {
    title: 'हवामान',
    text: 'प्रत्येक तालुक्याचा 7 दिवसांचा अंदाज.',
    today: 'आजचे',
    unit: 'कमाल / किमान तापमान',
    source: 'हवामान माहिती:',
    link: 'जिल्ह्याचा अंदाज पहा',
  },
  video: {
    title: 'रोजचा व्हिडिओ',
    text: 'रोज एक नवीन धडा, मराठीत.',
    link: 'YouTube वर पहा',
    covers: ['methods', 'cereals', 'vegetables'],
  },
} as const;

export const harvest = {
  label: 'शाळेत सामील व्हा',
  headline: ['आजपासून', 'शेतकरी शाळेत या.'],
  actions: [
    { icon: 'youtube', text: 'YouTube सबस्क्राइब', href: links.youtube },
    { icon: 'whatsapp', text: 'WhatsApp चॅनेल', href: links.whatsapp },
    { icon: 'facebook', text: 'Facebook पेज', href: links.facebook },
  ],
} as const;

export const footer = {
  mission: 'महाराष्ट्रातील शेतकऱ्यांसाठी रोज एक मराठी व्हिडिओ.',
  nav: 'तळातील दुवे',
  links: [
    { text: 'YouTube', href: links.youtube },
    { text: 'WhatsApp', href: links.whatsapp },
    { text: 'Facebook', href: links.facebook },
    { text: 'बाजारभाव', href: links.prices },
    { text: 'हवामान', href: links.weather },
  ],
  disclaimer: 'माहितीसाठी स्थानिक कृषी केंद्राचा सल्ला घ्या.',
} as const;

export const missing = {
  title: 'हे पान सापडले नाही',
  home: 'मुख्य पानावर जा',
} as const;
