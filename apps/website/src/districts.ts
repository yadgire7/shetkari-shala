/** The 35 districts, with the folder names both the price and weather sites use.
 *  `hq` is the headquarters taluka on the weather site, where its name differs. */
export interface District {
  slug: string;
  name: string;
  hq?: string;
}
export const districts: District[] = [
  { slug: 'ahilyanagar', name: 'अहिल्यानगर', hq: 'nagar' },
  { slug: 'akola', name: 'अकोला' },
  { slug: 'amravati', name: 'अमरावती' },
  { slug: 'beed', name: 'बीड' },
  { slug: 'bhandara', name: 'भंडारा' },
  { slug: 'buldhana', name: 'बुलढाणा' },
  { slug: 'chandrapur', name: 'चंद्रपूर' },
  { slug: 'chhatrapati-sambhajinagar', name: 'छत्रपती संभाजीनगर' },
  { slug: 'dharashiv', name: 'धाराशिव' },
  { slug: 'dhule', name: 'धुळे' },
  { slug: 'gadchiroli', name: 'गडचिरोली' },
  { slug: 'gondiya', name: 'गोंदिया' },
  { slug: 'hingoli', name: 'हिंगोली' },
  { slug: 'jalgaon', name: 'जळगाव' },
  { slug: 'jalna', name: 'जालना' },
  { slug: 'kolhapur', name: 'कोल्हापूर', hq: 'karvir' },
  { slug: 'latur', name: 'लातूर' },
  { slug: 'mumbai', name: 'मुंबई', hq: 'mumbai-city' },
  { slug: 'nagpur', name: 'नागपूर', hq: 'nagpur-urban' },
  { slug: 'nanded', name: 'नांदेड' },
  { slug: 'nandurbar', name: 'नंदुरबार' },
  { slug: 'nashik', name: 'नाशिक' },
  { slug: 'palghar', name: 'पालघर' },
  { slug: 'parbhani', name: 'परभणी' },
  { slug: 'pune', name: 'पुणे', hq: 'pune-city' },
  { slug: 'raigad', name: 'रायगड', hq: 'alibag' },
  { slug: 'ratnagiri', name: 'रत्नागिरी' },
  { slug: 'sangli', name: 'सांगली', hq: 'miraj' },
  { slug: 'satara', name: 'सातारा' },
  { slug: 'sindhudurg', name: 'सिंधुदुर्ग', hq: 'kudal' },
  { slug: 'solapur', name: 'सोलापूर', hq: 'solapur-north' },
  { slug: 'thane', name: 'ठाणे' },
  { slug: 'wardha', name: 'वर्धा' },
  { slug: 'washim', name: 'वाशिम' },
  { slug: 'yavatmal', name: 'यवतमाळ' },
];
