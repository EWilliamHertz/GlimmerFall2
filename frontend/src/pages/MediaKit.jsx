import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Download, ExternalLink, FileText, Image as ImageIcon } from "lucide-react";
import { CARDBACK, RARITY_ICONS } from "@/lib/factions";

const LAUNCH_KITS = [
  {
    id: "press-kit",
    testId: "download-press-kit",
    title: "Press Kit One-Pager (.docx)",
    subtitle: "6-world Nexus, 322-card AWK specs, 4 Starter Decks, 300-box waitlist & press contacts",
    filename: "GlimmerFall_Press_Kit_OnePager.docx",
    url: "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/kits/GlimmerFall_Press_Kit_OnePager.docx",
    accent: "text-[#F2A900] bg-[#F2A900]/15 border-[#F2A900]/30",
  },
  {
    id: "kickstarter-blueprint",
    testId: "download-kickstarter-blueprint",
    title: "Kickstarter Campaign Blueprint (.docx)",
    subtitle: "500-box First Edition allocation, pledge tiers, stretch goals, 30-day timeline & logistics",
    filename: "GlimmerFall_Kickstarter_Campaign_Blueprint.docx",
    url: "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/kits/GlimmerFall_Kickstarter_Campaign_Blueprint.docx",
    accent: "text-[#9B30FF] bg-[#9B30FF]/15 border-[#9B30FF]/30",
  },
  {
    id: "lgs-wholesale-kit",
    testId: "download-lgs-wholesale-kit",
    title: "LGS Wholesale Pitch Kit (.docx)",
    subtitle: "€52 / 520 SEK wholesale pricing, 6-box min. case, 12-card collation & Sanctioned OP perks",
    filename: "GlimmerFall_LGS_Wholesale_Pitch_Kit.docx",
    url: "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/kits/GlimmerFall_LGS_Wholesale_Pitch_Kit.docx",
    accent: "text-[#00BFFF] bg-[#00BFFF]/15 border-[#00BFFF]/30",
  },
];

export default function MediaKit() {
  const [cards, setCards] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get("/cards")
      .then((res) => {
        setCards(res.data.filter(c => c.image_url && c.image_url !== "None"));
        setLoading(false);
      })
      .catch((e) => {
        console.error(e);
        setLoading(false);
      });
  }, []);

  const otherAssets = [
    { name: "Card Back", url: CARDBACK },
    { name: "Common Rarity Icon", url: RARITY_ICONS.Common },
    { name: "Uncommon Rarity Icon", url: RARITY_ICONS.Uncommon },
    { name: "Rare Rarity Icon", url: RARITY_ICONS.Rare },
    { name: "Epic Rarity Icon", url: RARITY_ICONS.Epic },
    { name: "Mythic Rarity Icon", url: RARITY_ICONS.Mythic }
  ];

  return (
    <div data-testid="media-kit-page" className="max-w-7xl mx-auto px-5 py-12">
      <div className="mb-10 text-center">
        <h1 className="font-display text-4xl md:text-5xl font-black mb-4">GlimmerFall Media Kit</h1>
        <p className="text-white/60 max-w-2xl mx-auto font-head">
          This is a private page for graphic designers and partners containing raw, borderless artwork and branding assets. Click on the external link icon to open the full-resolution image hosted on Vercel Blob, or right-click to save.
        </p>
      </div>

      <div data-testid="launch-kits-section" className="mb-14">
        <h2 className="text-2xl font-bold font-head mb-6 flex items-center gap-2 border-b border-white/10 pb-2">
          <FileText className="w-6 h-6 text-[#F2A900]" /> Official Press &amp; Launch Kits (.docx)
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {LAUNCH_KITS.map((kit) => (
            <a
              key={kit.id}
              data-testid={kit.testId}
              href={kit.url}
              target="_blank"
              rel="noreferrer"
              download={kit.filename}
              className="glass rounded-xl p-5 flex items-start gap-4 border border-white/10 hover:border-[#F2A900]/50 hover:bg-white/5 transition-all group"
            >
              <div className={`p-3 rounded-xl border shrink-0 ${kit.accent}`}>
                <Download className="w-5 h-5" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="font-bold text-white font-head text-sm group-hover:text-[#F2A900] transition-colors">
                  {kit.title}
                </div>
                <p className="text-xs text-white/60 mt-1 leading-relaxed">
                  {kit.subtitle}
                </p>
                <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#00BFFF] mt-2">
                  1-Click Download (.docx) <ExternalLink className="w-3 h-3" />
                </span>
              </div>
            </a>
          ))}
        </div>
      </div>

      <div className="mb-16">
        <h2 className="text-2xl font-bold font-head mb-6 flex items-center gap-2 border-b border-white/10 pb-2">
          <ImageIcon className="w-6 h-6 text-[#F2A900]" /> Core Branding Assets
        </h2>
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-4">
          {otherAssets.map((asset) => (
            <div key={asset.name} className="glass rounded-xl p-4 flex flex-col items-center justify-center group relative overflow-hidden">
              <div className="h-24 w-full flex items-center justify-center mb-3">
                <img src={asset.url} alt={asset.name} className="max-h-full max-w-full object-contain" />
              </div>
              <span className="text-xs font-head text-white/70 text-center">{asset.name}</span>
              <a 
                href={asset.url} 
                target="_blank" 
                rel="noreferrer" 
                className="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center text-white hover:text-[#00BFFF]"
              >
                <ExternalLink className="w-6 h-6" />
              </a>
            </div>
          ))}
        </div>
      </div>

      <div>
        <h2 className="text-2xl font-bold font-head mb-6 flex items-center gap-2 border-b border-white/10 pb-2">
          <ImageIcon className="w-6 h-6 text-[#00BFFF]" /> Official AWK Cards ({cards.length})
        </h2>
        {loading ? (
          <div className="py-12 text-center text-white/50 animate-pulse font-head">Loading Official AWK Cards...</div>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-4">
            {cards.map((card) => (
              <div key={card.id} className="glass rounded-xl overflow-hidden group relative">
                <div className="aspect-[63/88] bg-black">
                  <img src={card.image_url} alt={card.name} className="w-full h-full object-cover" loading="lazy" />
                </div>
                <div className="p-3">
                  <h3 className="font-bold text-sm truncate">{card.name}</h3>
                  <p className="text-xs text-white/50 truncate">{card.faction}</p>
                </div>
                <a 
                  href={card.image_url} 
                  target="_blank" 
                  rel="noreferrer" 
                  className="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition-opacity flex flex-col gap-2 items-center justify-center text-white font-head text-sm"
                >
                  <ExternalLink className="w-6 h-6 mb-1 hover:text-[#00BFFF]" />
                  <span className="hover:text-[#00BFFF]">View Full Res</span>
                </a>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
