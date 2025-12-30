# md-formula-augmenter

This tool scans a folder of images containing mathematical formulas, recognizes the formulas using **Pix2Text**, and
automatically **augments a Markdown file** by appending the corresponding LaTeX formulas next to each image reference.

It is particularly useful for:

* digitizing math-heavy books or notes,

---

### Features

* Formula recognition from images (`.jpg`, `.jpeg`, `.png`, `.bmp`)
* Automatic in-place update of Markdown files
* Robust Markdown image parsing (handles titles and angle brackets)

---

### Example

Markdown before:

```markdown
Here is the formula:

![](images/formula1.png)
```

Markdown after:

```markdown
Here is the formula:

![](images/formula1.png) $\\int_0^\\infty e^{-x^2} dx$
```

---

### Requirements
* Python **3.8+**
* [Pix2Text](https://github.com/breezedeus/pix2text)

Install dependencies:

```bash
pip install pix2text
```

---

### Usage

##### Basic usage

```bash
python script.py <images_folder> <markdown_file>
```

Example:

```bash
python script.py ./images notes.md
```

---

##### Recursive image scan

If images are located in subfolders:

```bash
python script.py ./images notes.md --recursive
```

---

##### Relative image paths

If your Markdown file references images using relative paths (e.g. `subdir/img.png`):

```bash
python script.py ./images notes.md --recursive --use-relative-paths
```

This avoids collisions when multiple images share the same filename.
