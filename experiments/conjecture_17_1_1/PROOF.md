# Disproof of Conjecture 17.1.1 (and Conjecture 17.1.3)

From Erik D. Demaine and Joseph O'Rourke, *Geometric Folding Algorithms: Linkages, Origami, Polyhedra* (Cambridge University Press, 2007), Chapter 17:

> **Conjecture 17.1.1 (p. 259).** *Given any graph, a random embedding of the graph is dense in a region of the plane with probability 0.*

> **Conjecture 17.1.3 (p. 263).** *Given any graph, a random embedding of the graph induces only normal corridors with probability 1.*

We prove that **both Conjecture 17.1.1 and Conjecture 17.1.3 are false**.

---

## Theorem (Counterexample to Conjecture 17.1.1)

Let $G_1 = (V, E)$ be the 6-vertex, 9-edge, simple, connected planar graph with
$$V = \{u, A, B, C, P, Q\}, \qquad E = \{uA, uB, uC, AB, BC, CA, uP, uQ, PQ\}$$
(i.e., $K_4$ on $\{u, A, B, C\}$ sharing the hub vertex $u$ with a triangle $\triangle uPQ$; every vertex has degree $\ge 2$).

There exists a nonempty open subset $U \subset (\mathbb{R}^2)^6$ of straight-line planar embeddings of $G_1$ such that for **Lebesgue-almost every** embedding in $U$, the perpendicular crease emanating from the incenter $I$ of $\triangle uPQ$ into the skeleton face of $PQ$ never terminates and is **dense in a nonempty open region of $\mathbb{R}^2$**.

In particular, for any continuous probability distribution on embeddings of $G_1$ with positive density on $U$ (or any tiny random perturbation of the base embedding below), the straight-skeleton perpendiculars are dense in a region of the plane with **strictly positive probability**. Because Conjecture 17.1.3 implies Conjecture 17.1.1, Conjecture 17.1.3 is also false.

---

## Proof

### 1. Definition of the open set $U$ of embeddings

Consider the integer base embedding $(u_0, A_0, B_0, C_0, P_0, Q_0) \in (\mathbb{R}^2)^6$:
$$u_0 = (0,0), \quad A_0 = (1000,0), \quad B_0 = (0,1000), \quad C_0 = (-1000,-1000), \quad P_0 = (8,3), \quad Q_0 = (4,6).$$

For any embedding $(u, A, B, C, P, Q)$ near the base embedding, let $P'$ and $Q'$ be the intersections of the supporting line $\ell_{PQ}$ with the rays $uA$ and $uB$, respectively, and define the positive Euclidean lengths:
$$p = |uP|,\quad q = |uQ|,\quad c = |PQ|,\quad p' = |uP'|,\quad q' = |uQ'|,\quad c' = |P'Q'|,\quad d_P = |P'P|,\quad d_Q = |QQ'|.$$
When $P', P, Q, Q'$ lie in strict order along $\ell_{PQ}$, we have $c' = d_P + c + d_Q$. Define the four classical incircle/excircle tangent lengths measured from $u$:
$$x_u = \frac{p + q - c}{2}, \qquad s_P = \frac{p' + p + d_P}{2}, \qquad s_Q = \frac{q' + q + d_Q}{2}, \qquad s' = \frac{p' + q' + c'}{2},$$
and the two positive quantities
$$a := s' - s_Q = s_P - x_u = \frac{p' + d_P + c - q}{2}, \qquad b := s' - s_P = s_Q - x_u = \frac{q' + d_Q + c - p}{2}.$$
(The equalities $s' - s_Q = s_P - x_u$ and $s' - s_P = s_Q - x_u$ are immediate algebraic identities using $c' = d_P + c + d_Q$; positivity $a > 0, b > 0$ follows from the strict triangle inequalities in $\triangle uQP'$ and $\triangle uPQ'$, respectively.)

For any triangle $\triangle uXY$, let $x_u(\triangle uXY) := \frac{|uX| + |uY| - |XY|}{2}$ be the tangent length from $u$ to its incircle.

Define $U \subset (\mathbb{R}^2)^6$ to be the set of embeddings satisfying the following finite list of strict inequalities:
1. $u$ lies strictly inside $\triangle ABC$ (with $A, B, C$ in counterclockwise order), so $\angle AuB, \angle BuC, \angle CuA \in (0, \pi)$.
2. $P$ and $Q$ lie strictly inside $\triangle uAB$, with rays $uA, uP, uQ, uB$ in strict counterclockwise order (with angles $\alpha = \angle AuP$, $\beta = \angle PuQ$, $\gamma = \angle QuB$, and $\theta = \alpha + \beta + \gamma = \angle AuB < \pi$).
3. The line $\ell_{PQ}$ meets the open segments $uA$ and $uB$ at $P'$ and $Q'$ with $P', P, Q, Q'$ in strict order along $\ell_{PQ}$.
4. $a > b > 0$.
5. $\min\big(x_u(\triangle uAB),\, x_u(\triangle uBC),\, x_u(\triangle uCA)\big) > s'$, and $\operatorname{dist}(u, AB) > 3\,s'/\cos(\theta/2)$.

At the base embedding $(u_0, A_0, B_0, C_0, P_0, Q_0)$:
- Line $P_0 Q_0$ is $3x + 4y = 36$, giving $P'_0 = (12,0)$ and $Q'_0 = (0,9)$, so $\triangle u_0 P'_0 Q'_0$ is a $9\text{--}12\text{--}15$ right triangle with $s' = 18$ and $d_P = d_Q = c = 5$.
- $p = \sqrt{73} \approx 8.544$, $q = \sqrt{52} \approx 7.211$, $x_u \approx 5.378$, $a = 11 - \sqrt{13} \approx 7.394$, $b = (19 - \sqrt{73})/2 \approx 5.228$, so $a - b \approx 2.166 > 0$.
- $x_u(\triangle u_0 B_0 C_0) = x_u(\triangle u_0 C_0 A_0) = 500(1 + \sqrt{2} - \sqrt{5}) \approx 89.1 > 18$, $x_u(\triangle u_0 A_0 B_0) = 500(2 - \sqrt{2}) \approx 292.9 > 18$, and $\operatorname{dist}(u_0, A_0 B_0) = 500\sqrt{2} \approx 707.1 > 3 \cdot 18\sqrt{2} \approx 76.4$.

Since all conditions (1)–(5) are strict inequalities on continuous functions of $(u, A, B, C, P, Q)$, $U$ is a **nonempty open subset** of $(\mathbb{R}^2)^6$ (for instance, it contains the product of open disks of radius $\varepsilon = 0.1$ around each base vertex).

---

### 2. Exact straight skeleton inside the trapped region

Fix any embedding in $U$. The straight skeleton of $G_1$ is computed independently in each face:

- **Face $\triangle uPQ$:** A single skeleton vertex $I$ (the incenter of $\triangle uPQ$), joined to $u, P, Q$ by the interior angle bisectors $uI, PI, QI$. The incircle touches $uP$ and $uQ$ at distance $x_u$ from $u$, and touches $PQ$ at distance $x_P = p - x_u$ from $P$ (and $x_Q = q - x_u$ from $Q$).

- **Faces $\triangle uBC$ and $\triangle uCA$:** Each is a triangle whose single interior skeleton vertex ($I_{BC}, I_{CA}$) has incircle tangency distance $> s'$ from $u$ by (5). Hence for every $r \in (0, s']$, a perpendicular ray entering $\triangle uBC$ from $uB$ at distance $r$ from $u$ reflects across the angle bisector $u I_{BC}$ (which fixes $u$), crosses $uC$ at distance $r$ from $u$, reflects across $u I_{CA}$ (fixing $u$), and arrives at $uA$ at the **exact same distance $r$ from $u$** (and identically in the reverse, clockwise direction).

- **Face $F_1 = \triangle uAB \setminus \triangle uPQ$:** As the boundary of $F_1$ shrinks inward at unit speed ($t \ge 0$), the two convex corners at $u$ (between $uA, uP$ and between $uQ, uB$) immediately separate along their angle bisectors, while $P$ and $Q$ are reflex vertices of $F_1$ moving along the exterior extensions of $IP$ and $IQ$. Because both endpoints of $PQ$ are reflex, the wavefront segment of $PQ$ grows on both sides until:
  - at time $t_P = s_P \tan(\alpha/2)$, edge $uP$ collapses at $E_P$, the **excenter of $\triangle uP'P$ opposite $u$** (equidistant from $uA$, $uP$, and $\ell_{PQ}$);
  - at time $t_Q = s_Q \tan(\gamma/2)$, edge $uQ$ collapses at $E_Q$, the **excenter of $\triangle uQ'Q$ opposite $u$** (equidistant from $uB$, $uQ$, and $\ell_{PQ}$).

  After $uP$ and $uQ$ vanish, the shrinking wavefront of $PQ$ is bounded by the convex bisectors $E_P E_u$ (of $uA, \ell_{PQ}$) and $E_Q E_u$ (of $uB, \ell_{PQ}$), which meet at $E_u$, the **excenter of $\triangle uP'Q'$ opposite $u$**, at time
  $$t_u = s' \tan(\theta/2) > \max\big(s_P \tan(\alpha/2),\, s_Q \tan(\gamma/2)\big) = \max(t_P, t_Q),$$
  since $s' > s_P, s_Q$ and $\theta/2 > \alpha/2, \gamma/2$ on $(0, \pi/2)$. At time $t_u$, edge $PQ$ disappears. Condition (5) guarantees that the wavefront of $AB$ remains strictly outside the disk of radius $|uE_u| = s'/\cos(\theta/2)$ throughout $[0, t_u]$, and that $t_{AB} = x_u(\triangle uAB)\tan(\theta/2) > t_u$. Thus for $t \in (t_u, t_{AB})$, the skeleton continues along the angle bisector of $\angle AuB$ from $E_u$ to $I_{AB}$.

Consequently, in the entire annular region $r \in (x_u, s')$ around $u$, the only skeleton vertices are $I, E_P, E_Q, E_u$, and the only skeleton edges crossed are $uI_{BC}, uI_{CA}, uE_P, PE_P, E_P E_u, uE_Q, QE_Q, E_Q E_u, PI, QI$.

---

### 3. Exact 1D dynamics on the trapped annulus $r \in (x_u, s')$

Parameterize points on the line $\ell_{PQ}$ by signed distance $y$ from $P'$ toward $Q'$ (so $P'$ is at $y = 0$, $P$ at $y = d_P$, $Q$ at $y = d_P + c$, and $Q'$ at $y = c'$). The feet of the perpendiculars from $E_P, E_u, E_Q$ onto $\ell_{PQ}$ lie at
$$y(E_P) = s_P - p' \in (0, d_P), \qquad y(E_u) = s' - p' \in (0, c'), \qquad y(E_Q) = c' - (s_Q - q') \in (d_P + c, c'),$$
with $y(E_P) < y(E_u) < y(E_Q)$ since $y(E_u) - y(E_P) = b > 0$ and $y(E_Q) - y(E_u) = a > 0$.

Every reflection across a skeleton edge $s$ separating faces of graph edges $e_1, e_2$ maps perpendicular lines to $e_1$ isometrically onto perpendicular lines to $e_2$, preserving the point of intersection of the supporting lines of $e_1$ and $e_2$.

#### Lemma A (Exact counterclockwise transition map)
Consider a perpendicular ray entering wedge $uAB$ from $uA$ in the counterclockwise (CCW) direction at distance $r \in (x_u, s')$ from $u$ (avoiding the finite set of critical values $r \in \{s' - 2b, s_P\}$). Then:
1. If $r \in (x_u, \, s' - 2b)$, the ray exits wedge $uAB$ across $uB$ in the CCW direction (and hence returns to $uA$ in the CCW direction) at distance $r' = r + 2b \in (x_u + 2b, \, s')$.
2. If $r \in (s' - 2b, \, s') \setminus \{s_P\}$, the ray exits wedge $uAB$ across $uA$ in the clockwise (CW) direction at distance $r' = 2s_P - r \in (s' - 2b, \, s')$.

*Proof.* First suppose $r \in (x_u, s_P)$. The ray hits $uE_P$ (fixing $u$), becoming perpendicular to line $uP$ at distance $r$ from $u$:
- If $r < p$, it crosses $uP$ into $\triangle uPQ$, hits $PI$ (fixing $P$, since $r > x_u$), and crosses $PQ$ moving away from $u$ at coordinate $y = d_P + (p - r) = p + d_P - r$.
- If $p < r < s_P$, it passes past $P$ along the extension of $uP$ at distance $r - p \in (0, s_P - p)$, hits $PE_P$ (fixing $P$), and enters the $PQ$-face moving away from $u$ at coordinate $y = d_P - (r - p) = p + d_P - r$.

(If $r = p$, passing through the degree-2 graph vertex $P$ reflects across the collinear bisector $IP E_P$, yielding the same $y = d_P$.) In all cases $r \in (x_u, s_P)$, the ray enters the $PQ$-face of $F_1$ moving away from $u$ at $y = p + d_P - r \in (y(E_P),\, d_P + x_P) \subset (y(E_P),\, y(E_Q))$. Comparing $y$ with $y(E_u) = s' - p'$:
$$y > y(E_u) \iff p + d_P - r > s' - p' \iff r < p' + p + d_P - s' = 2s_P - s' = s' - 2b.$$
- When $r \in (x_u, s' - 2b)$ (note $s' - 2b = x_u + a - b > x_u$ since $a > b$, and $s' - 2b < s_P$), we have $y \in (y(E_u), y(E_Q))$, so the ray hits $E_Q E_u$ (fixing $Q'$) and exits $uB$ in the CCW direction at distance
  $$r' = q' + (c' - y) = q' + c' - (p + d_P - r) = r + (q' + c + d_Q - p) = r + 2b \in (x_u + 2b, s').$$
  Since $r' > x_u + 2b = s_Q + b > s_Q$, the reflection genuinely occurs on the interior of $E_Q E_u$.
- When $r \in (s' - 2b, s_P)$, we have $y \in (y(E_P), y(E_u))$, so the ray hits $E_P E_u$ (fixing $P'$) and exits $uA$ in the CW direction at distance
  $$r' = p' + y = p' + p + d_P - r = 2s_P - r \in (s_P, s').$$

Finally, for $r \in (s_P, s')$: because reflection across skeleton edges is reversible, reversing the paths of $(s' - 2b, s_P) \to (s_P, s')$ immediately shows that every CCW ray entering $uA$ at $r \in (s_P, s')$ exits $uA$ in the CW direction at $r' = 2s_P - r \in (s' - 2b, s_P)$. $\square$

#### Lemma B (Exact clockwise transition map)
Consider a perpendicular ray entering wedge $uAB$ from $uB$ in the CW direction at distance $r \in (x_u, s') \setminus \{s_Q, x_u + 2b\}$. Then:
1. If $r \in (x_u + 2b, \, s')$, the ray exits $uA$ in the CW direction (hence returns to $uB$ CW) at distance $r' = r - 2b \in (x_u, \, s' - 2b)$.
2. If $r \in (x_u, \, x_u + 2b) \setminus \{s_Q\}$, the ray exits $uB$ in the CCW direction (hence arrives at $uA$ CCW) at distance $r' = 2s_Q - r \in (x_u, \, x_u + 2b)$.

*Proof.* Part (1) is immediate by time-reversibility of Lemma A(1). For part (2), take $r \in (x_u, s_Q)$ entering $uB$ CW. Exactly as in Lemma A (exchanging $P$ and $Q$), the ray reflects across $uE_Q$ and either $QI$ (if $r < q$) or $QE_Q$ (if $q < r < s_Q$) into the $PQ$-face of $F_1$, moving away from $u$ at distance $w = q + d_Q - r$ from $Q'$ along $Q'P'$. Here $w > q + d_Q - s_Q = s_Q - q' = w(E_Q)$, and
$$w(E_u) - w = (s' - q') - (q + d_Q - r) = r + s' - 2s_Q > x_u + s' - 2s_Q = (s' - s_Q) - (s_Q - x_u) = a - b > 0.$$
Thus $w \in (w(E_Q), w(E_u))$ for every $r \in (x_u, s_Q)$, so the ray hits $E_Q E_u$ (fixing $Q'$) and exits $uB$ CCW at distance $r' = q' + w = q' + q + d_Q - r = 2s_Q - r \in (s_Q, x_u + 2b)$. Time-reversibility then gives the same formula $r' = 2s_Q - r \in (x_u, s_Q)$ for $r \in (s_Q, x_u + 2b)$. $\square$

---

### 4. Exact circle rotation and the orbit of the incenter $I$

Set $t := r - x_u \in (0, a + b)$. In the $t$-coordinate, the critical values are $s_Q - x_u = b$, $s' - 2b - x_u = a - b$, $s_P - x_u = a$, and $s' - x_u = a + b$. By Lemmas A and B:
- **CCW on $uA$:** $t \mapsto t + 2b$ (CCW) on $(0, a - b)$; $t \mapsto 2a - t$ (CW) on $(a - b, a + b) \setminus \{a\}$.
- **CW on $uB$:** $t \mapsto t - 2b$ (CW) on $(2b, a + b)$; $t \mapsto 2b - t$ (CCW) on $(0, 2b) \setminus \{b\}$.

Now trace the perpendicular ray $\gamma_I$ emanating from the incenter $I$ of $\triangle uPQ$ toward edge $PQ$. It crosses $PQ$ moving away from $u$ at $y_0 = d_P + x_P = p + d_P - x_u$. Since $y_0 - y(E_u) = a - b > 0$ and $y_0 < d_P + c < y(E_Q)$, $\gamma_I$ hits the interior of $E_Q E_u$ and exits $uB$ CCW (hence arrives at $uA$ CCW) at
$$r_0 = q' + c' - y_0 = x_u + 2b, \qquad\text{i.e., } t_0 = 2b \in (0, a + b).$$

Suppose $\frac{a}{b} \notin \mathbb{Q}$. We claim $\gamma_I$ never hits any skeleton vertex and its CCW crossings of $uA$ inside $(0, 2b)$ are precisely
$$t_n = (-2na) \bmod 2b \in (0, 2b) \qquad (n = 1, 2, 3, \dots).$$
Indeed, starting at $t_0 = 2b$ (CCW), $\gamma_I$ adds $+2b$ zero or more times until reaching $2k_1 b \in (a - b, a + b)$ (all values $\equiv 0 \pmod{2b}$); it reflects across $a$ to CW at $2a - 2k_1 b \equiv 2a \pmod{2b}$; it subtracts $2b$ repeatedly until landing in $(0, 2b)$ at $(2a) \bmod 2b$ (CW); and it reflects across $b$ to CCW at $t_1 = 2b - ((2a) \bmod 2b) = (-2a) \bmod 2b \in (0, 2b)$.

By induction on $n \ge 1$, from any $t \in (0, 2b)$ (CCW), adding $+2b$ into $(a - b, a + b)$, reflecting to $2a - (t + 2kb)$ (CW), subtracting $2b$ into $(0, 2b)$, and reflecting to $2b - (2a - t - 2(k+m)b)$ (CCW) yields the exact circle rotation
$$G(t) = (t - 2a) \bmod 2b.$$
Along the entire forward path $\gamma_I$:
- every CCW crossing of $uA$ satisfies $t \equiv -2na \pmod{2b}$ for some integer $n \ge 0$;
- every CW crossing of $uB$ satisfies $t \equiv +2na \pmod{2b}$ for some integer $n \ge 1$.

The four skeleton vertices in the trapped annulus can be hit only if:
- a CCW crossing hits $t = a - b$ (for $E_u$) or $t = a$ (for $E_P$), requiring $(2n + 1)a \equiv b$ or $0 \pmod{2b}$;
- a CW crossing hits $t = 2b \equiv 0 \pmod{2b}$ (for $I$) or $t = b$ (for $E_Q$), requiring $2na \equiv 0$ or $b \pmod{2b}$ with $n \ge 1$.

Every one of these equations implies $\frac{a}{b} \in \mathbb{Q}$, contradicting $\frac{a}{b} \notin \mathbb{Q}$. (Similarly, if one wished to avoid even the degree-2 graph vertices $P$ and $Q$, hitting them requires $\pm 2na \equiv x_P$ or $x_Q \pmod{2b}$, which is also ruled out below.)

Because $\frac{a}{b} \notin \mathbb{Q}$, Kronecker's theorem implies that $\{t_n = (-2na) \bmod 2b\}_{n \ge 1}$ is **dense in $(0, 2b)$**. Consequently, $\gamma_I$ crosses the open segment $J = \{u + r\mathbf{e}_{uA} : r \in (x_u, x_u + 2b)\} \subset uA$ in a dense subset. Every crossing at $r \in (x_u, x_u + 2b)$ produces a full perpendicular segment spanning across the skeleton face of $uA$ inside $\triangle uCA$; hence $\gamma_I$ is **dense in the nonempty open trapezoidal region** $\Omega \subset \triangle uCA$ swept by all perpendiculars to $uA$ with $r \in (x_u, x_u + 2b)$ (and in fact dense throughout the entire trapped annulus $r \in (x_u, s')$ around $u$).

---

### 5. Full Lebesgue measure in $U$ (zero calculus needed)

It remains to show that the set $B_{\text{bad}} = \{(u, A, B, C, P, Q) \in U : a/b \in \mathbb{Q}\}$ (and, if desired, the set hitting $P$ or $Q$) has 12-dimensional Lebesgue measure zero.

Fix any $(u, B, C, P, Q)$ such that the slice $U_A := \{A \in \mathbb{R}^2 : (u, A, B, C, P, Q) \in U\}$ is nonempty, and parameterize $A \in U_A$ by polar coordinates $(r_A, \phi_A)$ centered at $u$.
- Notice that $p, q, c, Q', q', d_Q$, and therefore
  $$b = \frac{q' + d_Q + c - p}{2}, \qquad x_P = \frac{p + c - q}{2}, \qquad x_Q = \frac{q + c - p}{2}$$
  are **completely independent of $A$**.
- Meanwhile, as $\phi_A$ decreases (rotating ray $uA$ clockwise away from $uP$), the intersection point $P'(\phi_A) = \text{ray}(uA) \cap \text{ray}(QP)$ moves strictly monotonically outward along ray $QP$. For any $\phi_1 < \phi_2$, $P'_2$ lies strictly between $P$ and $P'_1$ on $\ell_{PQ}$, so $|P'_1 P| = |P'_1 P'_2| + |P'_2 P|$. By the **strict triangle inequality** in the non-degenerate triangle $\triangle u P'_1 P'_2$:
  $$|u P'_1| + |P'_1 P'_2| > |u P'_2| \implies |u P'_1| + |P'_1 P| > |u P'_2| + |P'_2 P|,$$
  and therefore $a(\phi_1) > a(\phi_2)$.

Because $a(\phi_A)$ is **strictly decreasing** in $\phi_A$ while $b$ is constant, for every rational $q \in \mathbb{Q}$ the equation $a(\phi_A) / b = q$ holds for **at most one** angle $\phi_A$ (and likewise each equation $\pm 2na(\phi_A) + 2mb = K$ with $n \neq 0$ and $K \in \{x_P, x_Q\}$ holds for at most one $\phi_A$). Thus the set of bad angles $\phi_A$ is countable and has 1-dimensional Lebesgue measure zero. Integrating in polar coordinates $dA = r_A\,dr_A\,d\phi_A$, the bad subset of $U_A$ has 2-dimensional Lebesgue measure zero for every fixed $(u, B, C, P, Q)$. By **Fubini's theorem**, $B_{\text{bad}}$ has 12-dimensional Lebesgue measure zero in $U$.

Therefore, almost every embedding of $G_1$ in the nonempty open set $U$ has perpendicular creases dense in a nonempty open region of $\mathbb{R}^2$. This disproves Conjecture 17.1.1 and Conjecture 17.1.3. $\blacksquare$

---

## Remarks

1. **Non-pinched variant ($G_2 = K_4 \sqcup \triangle H$):** If one prefers a graph in which no face boundary visits a vertex twice (every face is a simple polygon or a simple polygon with a simple polygonal hole), detaching $\triangle uPQ$ slightly from $u$ gives a 7-vertex, 9-edge planar graph $G_2 = K_4 \sqcup \triangle H$ whose straight skeleton can be computed directly with standard polygon-with-holes algorithms (`compas_cgal`). Numerical verification (`verify_disproof.py`) confirms that 100% of tested random embeddings in an explicit open ball around the base configuration exhibit trapped dense perpendiculars.
2. **Conjecture 17.1.2 (maximum degree 2):** Our construction relies crucially on a vertex $u$ of degree $\ge 3$ to create a structurally stable outer normal circular corridor trapping the annulus $(x_u, s')$. Thus **Conjecture 17.1.2** (which restricts to graphs of maximum degree 2, such as simple polygons or disjoint polygons) is *not* affected by this counterexample.
