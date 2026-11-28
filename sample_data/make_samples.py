"""Regenerates the sample course in this folder (Class 11 Biology: Cell and Energy).

    python sample_data/make_samples.py

Produces:
  Biology_Syllabus.txt                      -> doc type "Syllabus"
  Biology_Notes_Cell_and_Energy.pdf         -> doc type "Study Material"  (chapters 1-4, real multi-page PDF)
  Biology_Notes_Genetics.txt                -> doc type "Study Material"  (chapters 5-6)
  Biology_Past_Paper_2024.pdf               -> doc type "Past Papers"
  Biology_Past_Paper_2023.txt               -> doc type "Past Papers"
"""
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

OUT = Path(__file__).resolve().parent

SYLLABUS = """Class 11 Biology Syllabus: Cell and Energy

1. Cell Structure and Organelles
1.1 Cell Theory
1.2 Prokaryotic and Eukaryotic Cells
1.3 Organelles and Their Functions
1.4 Plant Cell Specific Structures

2. Photosynthesis
2.1 Overview of Photosynthesis
2.2 Light Reaction
2.3 Calvin Cycle
2.4 Factors Affecting Photosynthesis

3. Cellular Respiration
3.1 Overview of Cellular Respiration
3.2 Glycolysis
3.3 Krebs Cycle
3.4 Electron Transport Chain
3.5 Anaerobic Respiration and Fermentation

4. Enzymes
4.1 What Are Enzymes
4.2 Mechanism of Enzyme Action
4.3 Factors Affecting Enzyme Activity
4.4 Enzyme Inhibition

5. Cell Division
5.1 The Cell Cycle
5.2 Mitosis
5.3 Meiosis
5.4 Mitosis versus Meiosis

6. DNA and Protein Synthesis
6.1 Structure of DNA
6.2 DNA Replication
6.3 Transcription
6.4 Translation
"""

# (chapter title, [(section heading, paragraph)])
CH1 = ("Chapter 1: Cell Structure and Organelles", [
    ("1.1 Cell Theory", "The cell theory states that all living organisms are made of one or more cells. The cell is the basic unit of structure and function in living things. All cells arise from pre-existing cells through cell division. The theory was proposed by Matthias Schleiden and Theodor Schwann in 1838 and extended by Rudolf Virchow in 1855."),
    ("1.2 Prokaryotic and Eukaryotic Cells", "Prokaryotic cells lack a membrane-bound nucleus, and their DNA lies free in a region called the nucleoid. Eukaryotic cells have a true nucleus enclosed by a double membrane called the nuclear envelope. Prokaryotic cells are usually 1 to 10 micrometres in size, while eukaryotic cells are typically 10 to 100 micrometres. Prokaryotes have only small ribosomes of the 70S type, whereas eukaryotes have larger 80S ribosomes in their cytoplasm. Bacteria are the most common examples of prokaryotes."),
    ("1.3 Organelles and Their Functions", "The nucleus controls cell activities and stores the genetic material in the form of chromatin. Mitochondria are called the powerhouse of the cell because they produce most of the ATP during aerobic respiration. Ribosomes are the sites of protein synthesis and are made of ribosomal RNA and protein. The rough endoplasmic reticulum has ribosomes on its surface and helps in making proteins, while the smooth endoplasmic reticulum synthesises lipids. The Golgi apparatus modifies, sorts and packages proteins into vesicles for secretion. Lysosomes contain digestive enzymes that break down waste materials and worn-out organelles."),
    ("1.4 Plant Cell Specific Structures", "Plant cells have a rigid cell wall made of cellulose that gives the cell shape and protection. A large central vacuole stores water and maintains turgor pressure inside plant cells. Chloroplasts are found only in plant cells and algae, and they contain the green pigment chlorophyll. Animal cells do not have a cell wall, and they usually have small, temporary vacuoles."),
])
CH2 = ("Chapter 2: Photosynthesis", [
    ("2.1 Overview of Photosynthesis", "Photosynthesis is the process by which green plants, algae and some bacteria convert light energy into chemical energy stored in glucose. The overall equation is six molecules of carbon dioxide and six molecules of water forming one molecule of glucose and six molecules of oxygen in the presence of light. Photosynthesis takes place in the chloroplasts, which contain stacks of thylakoids called grana surrounded by a fluid called the stroma. The process has two stages, the light reaction and the Calvin cycle."),
    ("2.2 Light Reaction", "The light reaction occurs in the thylakoid membranes of the chloroplast. Chlorophyll absorbs light mainly in the blue and red regions of the spectrum and reflects green light. Absorbed light energy excites electrons in Photosystem II, and water is split in a process called photolysis, releasing oxygen as a by-product. The excited electrons move along an electron transport chain and the energy released is used to make ATP by photophosphorylation. In Photosystem I electrons are re-energised and used to reduce NADP+ to NADPH. The ATP and NADPH made in the light reaction are passed to the Calvin cycle."),
    ("2.3 Calvin Cycle", "The Calvin cycle takes place in the stroma of the chloroplast and does not need light directly. The enzyme RuBisCO fixes carbon dioxide by attaching it to a five-carbon sugar called RuBP. The resulting six-carbon compound splits immediately into two molecules of 3-phosphoglycerate. ATP and NADPH from the light reaction are used to convert 3-phosphoglycerate into G3P, a three-carbon sugar. One out of every six molecules of G3P leaves the cycle to build glucose, and the rest is used to regenerate RuBP. Three turns of the cycle are needed to fix three carbon dioxide molecules and produce one G3P."),
    ("2.4 Factors Affecting Photosynthesis", "Light intensity increases the rate of photosynthesis until another factor becomes limiting. Carbon dioxide concentration also increases the rate, and the normal atmosphere contains about 0.04 percent carbon dioxide. Temperature affects the enzymes of the Calvin cycle, and the rate falls sharply above about 40 degrees Celsius as enzymes denature. The factor in shortest supply is called the limiting factor, as described by Blackman in 1905."),
])
CH3 = ("Chapter 3: Cellular Respiration", [
    ("3.1 Overview of Cellular Respiration", "Cellular respiration is the process that releases energy from glucose and stores it in ATP. The overall equation for aerobic respiration is glucose plus six molecules of oxygen forming six molecules of carbon dioxide, six molecules of water and energy. One molecule of glucose can yield about 30 to 32 molecules of ATP in eukaryotic cells. Aerobic respiration has three main stages, glycolysis, the Krebs cycle and the electron transport chain."),
    ("3.2 Glycolysis", "Glycolysis takes place in the cytoplasm and does not require oxygen. One molecule of glucose, a six-carbon sugar, is broken down into two molecules of pyruvate, a three-carbon compound. Glycolysis produces a net gain of two ATP molecules and two NADH molecules per glucose. Because it needs no oxygen, glycolysis is common to both aerobic and anaerobic respiration."),
    ("3.3 Krebs Cycle", "Before the Krebs cycle, pyruvate enters the mitochondrial matrix and is converted into acetyl CoA, releasing one carbon dioxide molecule. The Krebs cycle takes place in the mitochondrial matrix. Acetyl CoA combines with oxaloacetate, a four-carbon compound, to form citrate, a six-carbon compound. For each turn of the cycle, the cell produces three NADH, one FADH2, one ATP and two carbon dioxide molecules. Two turns of the cycle are needed for each glucose molecule, because one glucose gives two acetyl CoA."),
    ("3.4 Electron Transport Chain", "The electron transport chain is located on the inner mitochondrial membrane. NADH and FADH2 donate electrons to the chain, and the energy released pumps protons into the intermembrane space. Protons flow back through the enzyme ATP synthase, and this flow drives the production of ATP in a process called oxidative phosphorylation. Oxygen is the final electron acceptor and combines with electrons and protons to form water. The electron transport chain produces the largest share of ATP in aerobic respiration."),
    ("3.5 Anaerobic Respiration and Fermentation", "When oxygen is not available, cells carry out fermentation after glycolysis. In animal muscle cells, pyruvate is converted into lactic acid, and this lactic acid build-up causes muscle fatigue. In yeast, pyruvate is converted into ethanol and carbon dioxide, which is used in baking and brewing. Fermentation yields only two ATP per glucose molecule, which is far less than aerobic respiration."),
])
CH4 = ("Chapter 4: Enzymes", [
    ("4.1 What Are Enzymes", "Enzymes are biological catalysts, almost all of which are proteins, that speed up chemical reactions in cells. They work by lowering the activation energy needed for a reaction to start. An enzyme is not used up in the reaction and can be used again and again. Each enzyme is specific and acts on a particular substrate."),
    ("4.2 Mechanism of Enzyme Action", "The substrate binds to a region of the enzyme called the active site, forming an enzyme-substrate complex. The lock and key model, proposed by Emil Fischer in 1894, says the active site has a fixed shape that exactly matches the substrate. The induced fit model, proposed by Daniel Koshland in 1958, says the active site changes shape slightly to fit the substrate after binding. Most scientists now prefer the induced fit model because it explains how enzymes can act on related substrates."),
    ("4.3 Factors Affecting Enzyme Activity", "Enzyme activity increases with temperature up to the optimum temperature, which is about 37 degrees Celsius for most human enzymes. Above the optimum, the enzyme loses its shape and is said to be denatured, so activity drops quickly. Each enzyme has an optimum pH, for example pepsin works best at about pH 2 and trypsin at about pH 8. Increasing substrate concentration raises the rate until all active sites are occupied, at which point the rate reaches its maximum, called Vmax."),
    ("4.4 Enzyme Inhibition", "A competitive inhibitor resembles the substrate and competes for the active site. Its effect can be reduced by adding more substrate. A non-competitive inhibitor binds to a site other than the active site and changes the shape of the enzyme, so adding more substrate does not remove its effect. Many poisons and medicines act as enzyme inhibitors; for example, penicillin inhibits an enzyme that bacteria use to build their cell walls."),
])
CH5 = ("Chapter 5: Cell Division", [
    ("5.1 The Cell Cycle", "The cell cycle is the ordered series of events through which a cell grows and divides. It has two main parts, interphase and the mitotic phase. Interphase has three stages: G1, when the cell grows, S phase, when DNA is replicated, and G2, when the cell prepares for division. Cells that stop dividing enter a resting stage called G0. Checkpoints in the cycle make sure DNA is undamaged before the cell divides."),
    ("5.2 Mitosis", "Mitosis produces two genetically identical daughter cells, each with the same number of chromosomes as the parent cell. Its stages are prophase, metaphase, anaphase and telophase. In prophase the chromosomes condense and the nuclear envelope breaks down. In metaphase the chromosomes line up at the equator of the cell. In anaphase the sister chromatids are pulled apart toward opposite poles. In telophase two new nuclear envelopes form, and cytokinesis then divides the cytoplasm. Mitosis is used for growth and repair of tissues."),
    ("5.3 Meiosis", "Meiosis produces four genetically different haploid cells, each with half the chromosome number of the parent cell. It involves two rounds of division, called meiosis I and meiosis II. Crossing over occurs in prophase I, when homologous chromosomes exchange segments of DNA. Crossing over and independent assortment of chromosomes create genetic variation. In humans meiosis takes place in the testes and ovaries to form gametes, and a human gamete has 23 chromosomes."),
    ("5.4 Mitosis versus Meiosis", "Mitosis has one division, whereas meiosis has two divisions. Mitosis gives two diploid cells, but meiosis gives four haploid cells. The daughter cells of mitosis are identical to the parent, while those of meiosis are genetically different. Mitosis happens in body cells, and meiosis happens only in reproductive cells."),
])
CH6 = ("Chapter 6: DNA and Protein Synthesis", [
    ("6.1 Structure of DNA", "DNA is a double helix made of two strands of nucleotides, as described by Watson and Crick in 1953. Each nucleotide contains a phosphate group, a deoxyribose sugar and one of four nitrogenous bases. The bases are adenine, thymine, guanine and cytosine. Adenine pairs with thymine through two hydrogen bonds, and guanine pairs with cytosine through three hydrogen bonds. The two strands run in opposite directions, which is called antiparallel."),
    ("6.2 DNA Replication", "DNA replication is semi-conservative, meaning each new DNA molecule has one old strand and one new strand. The enzyme helicase unwinds the double helix by breaking hydrogen bonds between the bases. DNA polymerase adds new nucleotides to the growing strand in the 5 prime to 3 prime direction. The leading strand is made continuously, while the lagging strand is made in short pieces called Okazaki fragments. The enzyme DNA ligase joins the Okazaki fragments together. Meselson and Stahl proved the semi-conservative model in 1958."),
    ("6.3 Transcription", "Transcription is the process of making a messenger RNA copy of a gene, and it takes place in the nucleus of eukaryotic cells. The enzyme RNA polymerase binds to a region called the promoter and builds the mRNA strand. In RNA, the base uracil replaces thymine. In eukaryotes, the pre-mRNA is processed by removing introns, which are non-coding sequences, and joining the exons, which are coding sequences. A cap and a poly-A tail are also added before the mRNA leaves the nucleus."),
    ("6.4 Translation", "Translation is the process of building a protein from the information in mRNA, and it takes place on ribosomes in the cytoplasm. The mRNA is read in groups of three bases called codons, and each codon codes for one amino acid. Transfer RNA molecules carry amino acids to the ribosome, and each tRNA has an anticodon that pairs with a codon. The start codon is AUG, which codes for methionine. Translation stops when the ribosome reaches a stop codon such as UAA, UAG or UGA. The amino acids are joined by peptide bonds to form a polypeptide chain."),
])

PAPER_2024 = ["Biology Annual Examination 2024", "Time: 3 hours    Maximum marks: 100", "Section A: Answer all questions", [
    "Explain the light reaction of photosynthesis and state where it occurs. (5 marks)",
    "Describe the Calvin cycle and the role of RuBisCO. (5 marks)",
    "Differentiate between prokaryotic and eukaryotic cells. (4 marks)",
    "Explain the lock and key and induced fit models of enzyme action. (5 marks)",
    "Describe the factors that affect enzyme activity. (5 marks)",
    "Outline the three stages of aerobic respiration and state where each occurs. (6 marks)",
    "Write short notes on lactic acid fermentation. (3 marks)",
    "List the stages of mitosis and describe what happens in metaphase. (4 marks)",
    "State the base pairing rules in DNA. (2 marks)",
    "What is the function of mitochondria in a cell? (2 marks)",
]]
PAPER_2023 = ["Biology Annual Examination 2023", "Time: 3 hours    Maximum marks: 100", "Section A: Answer all questions", [
    "Define photosynthesis and write its overall equation. (3 marks)",
    "What factors limit the rate of photosynthesis? Explain the term limiting factor. (4 marks)",
    "Explain how ATP is produced in the electron transport chain. (5 marks)",
    "Describe glycolysis and state its net products. (4 marks)",
    "What is a competitive inhibitor? How does it differ from a non-competitive inhibitor? (4 marks)",
    "Explain the effect of temperature and pH on enzymes. (4 marks)",
    "Distinguish between mitosis and meiosis. (5 marks)",
    "Describe the process of translation. (5 marks)",
    "Name the organelles involved in protein synthesis and secretion. (3 marks)",
    "Explain semi-conservative replication of DNA. (4 marks)",
]]


def notes_txt(chapters) -> str:
    out = []
    for title, sections in chapters:
        out.append(title.upper() if False else title)
        out.append("")
        for head, para in sections:
            out += [head, "", para, ""]
        out.append("")
    return "\n".join(out)


def build_pdf(path: Path, header: str, chapters=None, paper=None):
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=18, spaceAfter=10)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=13, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=11, leading=16, spaceAfter=6)
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm, topMargin=2 * cm, bottomMargin=2 * cm, title=header)
    story = []
    if chapters:
        for i, (title, sections) in enumerate(chapters):
            if i:
                story.append(PageBreak())
            story.append(Paragraph(title, h1))
            for j, (head, para) in enumerate(sections):
                story += [Paragraph(head, h2), Paragraph(para, body)]
                if j == 1:  # make each chapter span ~2 pages so page citations vary
                    story.append(Spacer(1, 11 * cm))
    else:
        t, sub, instr, qs = paper
        story += [Paragraph(t, h1), Paragraph(sub, body), Paragraph(instr, body), Spacer(1, 10)]
        for n, q in enumerate(qs, 1):
            story.append(Paragraph(f"{n}. {q}", body))
    doc.build(story)


def main():
    (OUT / "Biology_Syllabus.txt").write_text(SYLLABUS, encoding="utf-8")
    build_pdf(OUT / "Biology_Notes_Cell_and_Energy.pdf", "Biology Notes: Cell and Energy", chapters=[CH1, CH2, CH3, CH4])
    (OUT / "Biology_Notes_Genetics.txt").write_text(notes_txt([CH5, CH6]), encoding="utf-8")
    build_pdf(OUT / "Biology_Past_Paper_2024.pdf", "Biology 2024", paper=PAPER_2024)
    t, sub, instr, qs = PAPER_2023
    (OUT / "Biology_Past_Paper_2023.txt").write_text("\n".join([t, sub, instr, ""] + [f"{n}. {q}" for n, q in enumerate(qs, 1)]) + "\n", encoding="utf-8")
    print("Sample files written to", OUT)


if __name__ == "__main__":
    main()
